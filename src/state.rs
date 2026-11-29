//! Replicated state machine: incidents, responders, results and duplicate detection, the presence
//! directory in `discovery.rs` (D289), and the resource claims in `claims.rs` (D370), both applied
//! from here.
//!
//! Every node applies the same committed commands in the same order, so this code must be
//! deterministic: no clock, no randomness, no network, no `HashMap` iteration.
//!
//! - **First commit wins.** The first `CommitResult` applied for a request ID becomes its result.
//!   Later ones (a retry, or a second executor after a takeover) get `Outcome::Duplicate` with
//!   the winner and change nothing.
//! - **Plans that lost their responder.** A plan whose responder was taken while it travelled through
//!   the log is chosen again here, the same way on every node, at no extra log command (D241).
//! - **Stale plans.** A result whose responder is already held by another request, or unknown, is
//!   not recorded (`Outcome::Stale`); the executor plans again.
//! - **Digest.** A hash chain over every applied command and its outcome. Two nodes with the
//!   same digest at the same index applied the same log and hold the same state.
//! - **Status.** An incident's status is worked out when someone reads it, from the result and the
//!   hold (D142). The caller passes the time in; nothing here looks at a clock.
//! - **Phase 2 rows (D491-D496).** Online volunteers and resource offers get rows in the responder
//!   table from `phase2::FIRST_PHASE2_ID` up, made as their presence and offer commands apply
//!   (`phase2.rs`). Every Phase 1 read of the table stops below that ID, so Phase 1 is unchanged;
//!   the Phase 2 rows are read through their own functions, and a row may be sent only while its
//!   source is live at the directory's log clock and, for an offer, a unit is left.
//!
//! Owner: A (Raft and replication).

use std::collections::BTreeMap;
use std::hash::{Hash, Hasher};

use serde::{Deserialize, Serialize};

use crate::claims::{ClaimAttempt, Claims};
use crate::config::CampusConfig;
use crate::discovery::Directory;
use crate::phase2::{FIRST_PHASE2_ID, Phase2Rows, Source, is_phase2};
use crate::planner;
use crate::proto::{
    Command, CommandGroup, CommittedResult, IncidentQuery, IncidentStatus, IncidentView,
    MAX_INCIDENT_ROWS, NodeId, Outcome, Plan, PresenceRole, RequestId, Responder, ResponderId,
    ResultProposal, StaleReason, ZoneId,
};

/// A hold as it was made, for a node to follow the holds without scanning for them (D253).
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
pub struct HoldMade {
    pub responder: ResponderId,
    pub request: RequestId,
    pub executor: NodeId,
    pub severity: u8,
}

/// How many responders a choice made again at apply looks at (D253). It runs on every node under the
/// lock on the state, so it must not cost the whole table. The wider look is for a part with nobody
/// suitable in it, and a table this small is looked at whole.
const REPICK_LOOKS_AT: usize = 256;
const REPICK_LOOKS_WIDE: usize = 4096;

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ResponderSlot {
    pub responder: Responder,
    /// Request currently holding this responder.
    pub held_by: Option<RequestId>,
}

/// How many commands of each kind were applied, for reports and tests.
#[derive(Debug, Clone, Copy, Default, PartialEq, Eq, Serialize, Deserialize)]
pub struct Counters {
    pub committed: u64,
    pub duplicates: u64,
    pub stale: u64,
    /// Plans whose responder was taken, chosen again at apply (D241).
    pub repicked: u64,
    pub released: u64,
}

#[derive(Debug, Clone, Default, PartialEq, Eq, Serialize, Deserialize)]
pub struct CloudState {
    responders: BTreeMap<ResponderId, ResponderSlot>,
    results: BTreeMap<RequestId, CommittedResult>,
    /// Every hold made, oldest first. Not in the digest: the commands already decide it.
    hold_log: Vec<HoldMade>,
    counters: Counters,
    /// The presence directory, Part G's state machine on the same log (D69, D289).
    directory: Directory,
    /// Resource offers and claims, Part J's state machine on the same log (D69, D370).
    claims: Claims,
    /// Which responder rows are online volunteers and offer units (Part I, D491).
    phase2: Phase2Rows,
    /// The campus's zone count, from the config, for a volunteer's zone centre (D492, D499). Not
    /// replicated: every node reads the same config file. `None` means the config default.
    campus_zones: Option<ZoneId>,
    /// Log index of the last command applied (internal Raft entries are not counted).
    last_index: u64,
    digest: u64,
}

impl CloudState {
    pub fn new() -> Self {
        Self::default()
    }

    /// Set the campus's zone count from the config (D499). The node does this once at start, and
    /// keeps it across a reset or a snapshot.
    pub fn set_campus_zones(&mut self, zones: ZoneId) {
        self.campus_zones = Some(zones);
    }

    pub fn campus_zones(&self) -> Option<ZoneId> {
        self.campus_zones
    }

    fn zones(&self) -> ZoneId {
        self.campus_zones
            .unwrap_or_else(|| CampusConfig::default().zones)
    }

    /// Apply one committed log entry: its commands in order, each seeing what the one before it
    /// did. Each goes through [`apply`](Self::apply), so a group changes the state and the digest
    /// exactly as the same commands would one after another at this index (D133).
    pub fn apply_group(&mut self, index: u64, group: &CommandGroup) -> Vec<Outcome> {
        group.0.iter().map(|cmd| self.apply(index, cmd)).collect()
    }

    /// Apply one committed command found at Raft log index `index`.
    pub fn apply(&mut self, index: u64, cmd: &Command) -> Outcome {
        let outcome = match cmd {
            Command::RegisterResponders { responders } => {
                for r in responders {
                    self.responders
                        .entry(r.id)
                        .or_insert_with(|| ResponderSlot {
                            responder: r.clone(),
                            held_by: None,
                        });
                }
                Outcome::Applied
            }
            Command::CommitResult(proposal) => self.commit_result(index, proposal),
            Command::ReleaseResponder { responder, request } => {
                if let Some(slot) = self.responders.get_mut(responder) {
                    if slot.held_by == Some(*request) {
                        slot.held_by = None;
                        self.counters.released += 1;
                    }
                }
                Outcome::Applied
            }
            Command::PresenceRegister { record, lease } => {
                let outcome = self.directory.register(index, record, lease);
                self.sync_volunteer(record.user);
                Outcome::Presence(outcome)
            }
            Command::PresenceRenew {
                user,
                incarnation,
                lease,
            } => Outcome::Presence(self.directory.renew(index, *user, *incarnation, lease)),
            Command::PresenceDeregister {
                user,
                incarnation,
                at_ms,
            } => {
                let outcome = self
                    .directory
                    .deregister(index, *user, *incarnation, *at_ms);
                self.sync_volunteer(*user);
                Outcome::Presence(outcome)
            }
            Command::PresenceTick { at_ms } => {
                let outcome = self.directory.tick(index, *at_ms);
                self.sweep_phase2();
                Outcome::Presence(outcome)
            }
            Command::OfferResource { offer } => {
                let outcome = self.claims.offer(index, offer);
                if let Some(offer) = self.claims.offer_at(&offer.id) {
                    self.phase2.sync_offer(&mut self.responders, offer);
                }
                Outcome::Claim(outcome)
            }
            Command::ClaimResource {
                resource,
                claimant,
                quantity,
                speculative,
                at_ms,
            } => {
                let clock_ms = self.directory.clock_ms();
                let attempt = ClaimAttempt {
                    resource: *resource,
                    claimant: *claimant,
                    quantity: *quantity,
                    speculative: *speculative,
                    at_ms: *at_ms,
                };
                // The planner's holds on this offer's units count against its capacity too (D494).
                let reserved = self.phase2.held_units(&self.responders, resource);
                Outcome::Claim(self.claims.claim_beside(index, clock_ms, attempt, reserved))
            }
            Command::ReleaseClaim {
                resource,
                claimant,
                token,
            } => {
                // A release can grant waiting reconciliation entries (D382): the same clock and
                // planner holds as a claim, so a grant never passes the capacity either.
                let clock_ms = self.directory.clock_ms();
                let reserved = self.phase2.held_units(&self.responders, resource);
                Outcome::Claim(
                    self.claims
                        .release_beside(index, clock_ms, *resource, *claimant, *token, reserved),
                )
            }
            Command::ResolveReconciliation {
                resource,
                resolver,
                token,
                winner,
            } => Outcome::Claim(
                self.claims
                    .resolve(index, *resource, *resolver, *token, *winner),
            ),
        };
        self.last_index = index;
        self.digest = chain(self.digest, index, cmd, &outcome);
        outcome
    }

    fn commit_result(&mut self, index: u64, p: &ResultProposal) -> Outcome {
        if let Some(winner) = self.results.get(&p.request) {
            self.counters.duplicates += 1;
            return Outcome::Duplicate(winner.clone());
        }
        let mut plan = p.plan.clone();
        if let Some(responder) = p.plan.responder {
            let held = match self.responders.get(&responder) {
                None => {
                    self.counters.stale += 1;
                    return Outcome::Stale {
                        request: p.request,
                        responder,
                        reason: StaleReason::UnknownResponder,
                    };
                }
                // A Phase 2 row whose source went, or an offer with no unit left, is taken too.
                Some(slot) => slot.held_by.is_some() || !self.phase2_takeable(responder),
            };
            if held {
                // Taken while this plan travelled through the log. Choosing again here is the same
                // choice on every node, and costs no new plan and no new log command (D241).
                self.counters.repicked += 1;
                plan = self.pick_again(p);
            }
            if let Some(chosen) = plan.responder {
                if let Some(slot) = self.responders.get_mut(&chosen) {
                    slot.held_by = Some(p.request);
                    self.hold_log.push(HoldMade {
                        responder: chosen,
                        request: p.request,
                        executor: p.executor,
                        severity: p.incident.severity,
                    });
                }
            }
        }
        let result = CommittedResult {
            request: p.request,
            incident: p.incident.clone(),
            executor: p.executor,
            term: p.term,
            plan,
            age_ms: p.age_ms,
            assigned_at_ms: p.assigned_at_ms,
            log_index: index,
        };
        self.results.insert(p.request, result.clone());
        self.counters.committed += 1;
        Outcome::Committed(result)
    }

    /// The choice made again for a plan whose responder was taken (D241), from a part of the table
    /// (D253). Where the part starts depends only on the request, so every node chooses the same.
    fn pick_again(&self, p: &ResultProposal) -> Plan {
        let age_ms = p.assigned_at_ms.saturating_sub(p.incident.reported_at_ms);
        // The campus part stops below the Phase 2 rows, which have their own (D496).
        let top = self
            .responders
            .range(..FIRST_PHASE2_ID)
            .next_back()
            .map_or(0, |(id, _)| *id);
        let salt = sample_mix(p.request.client) ^ sample_mix(p.request.seq.rotate_left(17));
        let start = if self.responder_count() <= REPICK_LOOKS_AT {
            0
        } else {
            ResponderId::try_from(salt % (u64::from(top) + 1)).unwrap_or(0)
        };
        let looking_at = |count: usize| {
            self.responders
                .range(start..FIRST_PHASE2_ID)
                .chain(self.responders.range(..start))
                .take(count)
                .filter(|(_, slot)| slot.held_by.is_none())
                .map(|(_, slot)| &slot.responder)
        };
        // Phase 2 rows are looked at in their own part, with the same salt (D496). With none, the
        // choice is Phase 1's, made the same way.
        let phase2 = self.free_phase2_part(salt, REPICK_LOOKS_AT, REPICK_LOOKS_AT);
        if self.phase2.is_empty() {
            let plan = planner::pick(&p.incident, looking_at(REPICK_LOOKS_AT), age_ms);
            if plan.responder.is_some() {
                return plan;
            }
            return planner::pick(&p.incident, looking_at(REPICK_LOOKS_WIDE), age_ms);
        }
        let near: Vec<Responder> = looking_at(REPICK_LOOKS_AT)
            .cloned()
            .chain(phase2.iter().cloned())
            .collect();
        let plan = planner::pick(&p.incident, near.iter(), age_ms);
        if plan.responder.is_some() {
            return plan;
        }
        let wide: Vec<Responder> = looking_at(REPICK_LOOKS_WIDE)
            .cloned()
            .chain(self.free_phase2_part(salt, REPICK_LOOKS_WIDE, REPICK_LOOKS_WIDE))
            .collect();
        planner::pick(&p.incident, wide.iter(), age_ms)
    }

    /// Bring a volunteer's row in line with its directory record (D493).
    fn sync_volunteer(&mut self, user: crate::proto::UserId) {
        let zones = self.zones();
        let record = self.directory.entry(&user).map(|entry| &entry.record);
        self.phase2
            .sync_volunteer(&mut self.responders, user, record, zones);
    }

    /// Remove the Phase 2 rows whose source is gone and that nobody holds (D495): a volunteer
    /// with no record left, or one no longer a volunteer (a late record can still renew, so it
    /// keeps its row), and an offer past its end. On each
    /// `PresenceTick`, the command that moves the log clock when nothing else does, so a renewal
    /// costs no scan.
    fn sweep_phase2(&mut self) {
        let (directory, claims) = (&self.directory, &self.claims);
        let gone = |source: &Source| match source {
            Source::Volunteer { user, .. } => directory
                .entry(user)
                .is_none_or(|entry| entry.record.role != PresenceRole::VolunteerResponder),
            Source::Offer { .. } => !source_live(directory, claims, source),
        };
        self.phase2.sweep(&mut self.responders, gone);
    }

    /// Whether a plan may hold Phase 2 row `id` now: its source is live and, for an offer, a unit
    /// is left once the planner's holds and the claims are counted (D494, D495). Always true for a
    /// synthetic row.
    fn phase2_takeable(&self, id: ResponderId) -> bool {
        let Some(source) = self.phase2.source(id) else {
            return !is_phase2(id);
        };
        if !source_live(&self.directory, &self.claims, source) {
            return false;
        }
        match source {
            Source::Volunteer { .. } => true,
            Source::Offer { resource } => self.offer_units_left(resource) > 0,
        }
    }

    /// Units of an offer nobody holds or claims (D494).
    fn offer_units_left(&self, resource: &crate::proto::ResourceId) -> u32 {
        let Some(offer) = self.claims.offer_at(resource) else {
            return 0;
        };
        let used = self
            .claims
            .claimed(resource)
            .saturating_add(self.phase2.held_units(&self.responders, resource));
        offer.capacity.saturating_sub(used)
    }

    /// Whether Phase 2 row `id` may be planned with now: free, its source live and, for an offer,
    /// among the first free units the capacity leaves, so the planner never sees more units than
    /// there are (D494).
    fn phase2_free(&self, id: ResponderId, slot: &ResponderSlot) -> bool {
        if slot.held_by.is_some() {
            return false;
        }
        let Some(source) = self.phase2.source(id) else {
            return false;
        };
        if !source_live(&self.directory, &self.claims, source) {
            return false;
        }
        match source {
            Source::Volunteer { .. } => true,
            Source::Offer { resource } => {
                let left = self.offer_units_left(resource) as usize;
                self.phase2
                    .offer_rows(resource)
                    .iter()
                    .filter(|row| {
                        self.responders
                            .get(row)
                            .is_some_and(|slot| slot.held_by.is_none())
                    })
                    .position(|row| *row == id)
                    .is_some_and(|rank| rank < left)
            }
        }
    }

    /// The Phase 2 rows a plan may send now, as the planner's entries (one per capability for a
    /// volunteer, D493), from their own part of the table (D496): all of them below `sample_from`
    /// rows, else `looks_at` rows in a row from where `salt` lands, as `free_responders_part` does
    /// for the campus.
    pub fn free_phase2_part(
        &self,
        salt: u64,
        sample_from: usize,
        looks_at: usize,
    ) -> Vec<Responder> {
        self.phase2_part(salt, sample_from, looks_at)
            .filter(|(id, slot)| self.phase2_free(*id, slot))
            .flat_map(|(_, slot)| self.phase2.entries(slot))
            .collect()
    }

    /// The same part, held or not but live, for a lone node, whose own table takes over the holds
    /// (D124, D262). An offer gives the units its claims leave.
    pub fn phase2_part_for_lone(
        &self,
        salt: u64,
        sample_from: usize,
        looks_at: usize,
    ) -> Vec<Responder> {
        self.phase2_part(salt, sample_from, looks_at)
            .filter(|(id, _)| {
                self.phase2.source(*id).is_some_and(|source| match source {
                    Source::Volunteer { .. } => source_live(&self.directory, &self.claims, source),
                    Source::Offer { resource } => {
                        source_live(&self.directory, &self.claims, source)
                            && self.claims.offer_at(resource).is_some_and(|offer| {
                                let left =
                                    offer.capacity.saturating_sub(self.claims.claimed(resource));
                                self.phase2
                                    .offer_rows(resource)
                                    .iter()
                                    .position(|row| row == id)
                                    .is_some_and(|rank| rank < left as usize)
                            })
                    }
                })
            })
            .flat_map(|(_, slot)| self.phase2.entries(slot))
            .collect()
    }

    fn phase2_part(
        &self,
        salt: u64,
        sample_from: usize,
        looks_at: usize,
    ) -> Box<dyn Iterator<Item = (ResponderId, &ResponderSlot)> + '_> {
        let rows = self.responders.range(FIRST_PHASE2_ID..);
        if self.phase2.len() < sample_from {
            return Box::new(rows.map(|(id, slot)| (*id, slot)));
        }
        let Some((top, _)) = self.responders.last_key_value() else {
            return Box::new(std::iter::empty());
        };
        let span = u64::from(*top - FIRST_PHASE2_ID) + 1;
        let start = FIRST_PHASE2_ID + ResponderId::try_from(salt % span).unwrap_or(0);
        Box::new(
            self.responders
                .range(start..)
                .chain(self.responders.range(FIRST_PHASE2_ID..start))
                .take(looks_at)
                .map(|(id, slot)| (*id, slot)),
        )
    }

    /// Which Phase 2 rows there are (D491).
    pub fn phase2(&self) -> &Phase2Rows {
        &self.phase2
    }

    /// Phase 2 rows by kind, for `phase2_rows` (D497).
    pub fn phase2_counts(&self) -> Phase2Counts {
        let mut counts = Phase2Counts::default();
        for (id, source) in self.phase2.sources() {
            let live = source_live(&self.directory, &self.claims, source);
            let held = self
                .responders
                .get(&id)
                .is_some_and(|slot| slot.held_by.is_some());
            let (rows, lives, helds) = match source {
                Source::Volunteer { .. } => (
                    &mut counts.volunteers,
                    &mut counts.volunteers_live,
                    &mut counts.volunteers_held,
                ),
                Source::Offer { .. } => (
                    &mut counts.offer_units,
                    &mut counts.offer_units_live,
                    &mut counts.offer_units_held,
                ),
            };
            *rows += 1;
            *lives += usize::from(live);
            *helds += usize::from(held);
        }
        counts
    }

    /// How many holds have been made.
    pub fn holds_made(&self) -> usize {
        self.hold_log.len()
    }

    /// The holds made after the first `seen`, oldest first.
    pub fn holds_made_after(&self, seen: usize) -> &[HoldMade] {
        self.hold_log.get(seen..).unwrap_or(&[])
    }

    /// Whether this responder is still held for this request.
    pub fn is_holding(&self, responder: ResponderId, request: RequestId) -> bool {
        self.responders
            .get(&responder)
            .is_some_and(|slot| slot.held_by == Some(request))
    }

    pub fn result(&self, id: &RequestId) -> Option<&CommittedResult> {
        self.results.get(id)
    }

    /// Where an incident stands at `now_ms`, or `None` if nothing is committed for it.
    pub fn status_at(&self, id: &RequestId, now_ms: u64) -> Option<IncidentStatus> {
        let result = self.results.get(id)?;
        Some(result.status(self.is_held(result), now_ms))
    }

    /// Whether the responder this result sent is still held for it.
    fn is_held(&self, result: &CommittedResult) -> bool {
        result
            .plan
            .responder
            .and_then(|responder| self.responders.get(&responder))
            .is_some_and(|slot| slot.held_by == Some(result.request))
    }

    /// The records `query` asks for, read at `now_ms` (D145). One client's range costs only the rows
    /// returned, and sequence numbers start at the current time (D113), so the highest is the newest.
    pub fn incident_rows(
        &self,
        query: &IncidentQuery,
        now_ms: u64,
        ms_per_severity: u64,
    ) -> Vec<IncidentView> {
        let view = |result: &CommittedResult| IncidentView {
            id: result.request,
            incident: result.incident.clone(),
            status: result.status(self.is_held(result), now_ms),
            responder: result.plan.responder,
            priority: result.plan.priority,
            executor: result.executor,
            age_ms: result.age_ms,
            assigned_at_ms: result.assigned_at_ms,
            expires_at_ms: result.planned_end_ms(ms_per_severity),
            log_index: result.log_index,
        };
        match *query {
            IncidentQuery::One(id) => self.results.get(&id).map(view).into_iter().collect(),
            IncidentQuery::OfClient { client, limit } => {
                let first = RequestId { client, seq: 0 };
                let last = RequestId {
                    client,
                    seq: u64::MAX,
                };
                self.results
                    .range(first..=last)
                    .rev()
                    .take(limit.min(MAX_INCIDENT_ROWS) as usize)
                    .map(|(_, result)| view(result))
                    .collect()
            }
        }
    }

    pub fn results(&self) -> impl Iterator<Item = &CommittedResult> {
        self.results.values()
    }

    pub fn result_count(&self) -> usize {
        self.results.len()
    }

    pub fn responder(&self, id: ResponderId) -> Option<&ResponderSlot> {
        self.responders.get(&id)
    }

    /// The campus's responders, without the Phase 2 rows (D496): the campus registers itself
    /// while this is 0, and Phase 1's sampling counts by it.
    pub fn responder_count(&self) -> usize {
        self.responders.len() - self.phase2.len()
    }

    /// Every campus responder, held or not, in ID order.
    pub fn responders(&self) -> Vec<Responder> {
        self.responders
            .range(..FIRST_PHASE2_ID)
            .map(|(_, s)| s.responder.clone())
            .collect()
    }

    /// Campus responders not held by any request, in ID order.
    pub fn free_responders(&self) -> Vec<Responder> {
        self.responders
            .range(..FIRST_PHASE2_ID)
            .map(|(_, s)| s)
            .filter(|s| s.held_by.is_none())
            .map(|s| s.responder.clone())
            .collect()
    }

    /// The free ones among `looks_at` responders in a row, starting where `salt` lands (D238, D253).
    /// Reads only. Different salts give different parts, so plans running at once rarely pick the same
    /// responder, and the cost is the part and not the table. Zones and skills go round with the ID,
    /// so a run of IDs covers them evenly.
    pub fn free_responders_part(&self, salt: u64, looks_at: usize) -> Vec<Responder> {
        let Some((top, _)) = self.responders.range(..FIRST_PHASE2_ID).next_back() else {
            return Vec::new();
        };
        let start = ResponderId::try_from(salt % (u64::from(*top) + 1)).unwrap_or(0);
        self.responders
            .range(start..FIRST_PHASE2_ID)
            .chain(self.responders.range(..start))
            .take(looks_at)
            .filter(|(_, slot)| slot.held_by.is_none())
            .map(|(_, slot)| slot.responder.clone())
            .collect()
    }

    /// The same part of the table, held or not: for a lone node, whose own table takes over the
    /// holds (D124, D262).
    pub fn responders_part(&self, salt: u64, looks_at: usize) -> Vec<Responder> {
        let Some((top, _)) = self.responders.range(..FIRST_PHASE2_ID).next_back() else {
            return Vec::new();
        };
        let start = ResponderId::try_from(salt % (u64::from(*top) + 1)).unwrap_or(0);
        self.responders
            .range(start..FIRST_PHASE2_ID)
            .chain(self.responders.range(..start))
            .take(looks_at)
            .map(|(_, slot)| slot.responder.clone())
            .collect()
    }

    /// Every held responder with its holder's committed result, in responder ID order.
    pub fn holds(&self) -> Vec<(ResponderId, &CommittedResult)> {
        self.responders
            .iter()
            .filter_map(|(id, slot)| {
                let result = self.results.get(&slot.held_by?)?;
                Some((*id, result))
            })
            .collect()
    }

    pub fn counters(&self) -> Counters {
        self.counters
    }

    /// The presence directory (Part G, D289).
    pub fn directory(&self) -> &Directory {
        &self.directory
    }

    /// Resource offers and claims (Part J, D370).
    pub fn claims(&self) -> &Claims {
        &self.claims
    }

    /// Log index of the last applied command, 0 before the first.
    pub fn last_index(&self) -> u64 {
        self.last_index
    }

    /// Hash chain over every applied command; see the module docs.
    pub fn digest(&self) -> u64 {
        self.digest
    }
}

/// Phase 2 rows by kind, live and held, for `phase2_rows` (D497).
#[derive(Debug, Clone, Copy, Default, PartialEq, Eq)]
pub struct Phase2Counts {
    pub volunteers: usize,
    pub volunteers_live: usize,
    pub volunteers_held: usize,
    pub offer_units: usize,
    pub offer_units_live: usize,
    pub offer_units_held: usize,
}

/// Whether a Phase 2 row's source is there at the directory's log clock (D495): a live volunteer
/// record, or an offer whose `available_until_ms` the clock has not reached, the rule claims use.
fn source_live(directory: &Directory, claims: &Claims, source: &Source) -> bool {
    let clock_ms = directory.clock_ms();
    match source {
        Source::Volunteer { user, .. } => directory.entry(user).is_some_and(|entry| {
            entry.is_live(clock_ms) && entry.record.role == PresenceRole::VolunteerResponder
        }),
        Source::Offer { resource } => claims
            .offer_at(resource)
            .is_some_and(|offer| offer.available_until_ms > clock_ms),
    }
}

/// FNV-1a: fixed constants, so every node computes the same value.
struct Fnv(u64);

impl Hasher for Fnv {
    fn finish(&self) -> u64 {
        self.0
    }

    fn write(&mut self, bytes: &[u8]) {
        for b in bytes {
            self.0 ^= u64::from(*b);
            self.0 = self.0.wrapping_mul(0x0100_0000_01b3);
        }
    }
}

fn chain(prev: u64, index: u64, cmd: &Command, outcome: &Outcome) -> u64 {
    let mut h = Fnv(0xcbf2_9ce4_8422_2325);
    prev.hash(&mut h);
    index.hash(&mut h);
    cmd.hash(&mut h);
    outcome.hash(&mut h);
    h.finish()
}

/// Spreads an integer over all 64 bits, for [`CloudState::free_responders_part`].
pub fn sample_mix(mut x: u64) -> u64 {
    x ^= x >> 33;
    x = x.wrapping_mul(0xff51_afd7_ed55_8ccd);
    x ^= x >> 33;
    x = x.wrapping_mul(0xc4ce_b9fe_1a85_ec53);
    x ^ (x >> 33)
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::proto::{Capability, Category, Incident, Plan, Point, UserId};

    fn rid(seq: u64) -> RequestId {
        RequestId { client: 1, seq }
    }

    fn responder(id: ResponderId) -> Responder {
        Responder {
            id,
            zone: 0,
            location: Point { x: 0, y: 0 },
            capability: Capability::Medical,
        }
    }

    fn proposal(seq: u64, executor: u64, responder: Option<ResponderId>) -> Command {
        Command::CommitResult(ResultProposal {
            request: rid(seq),
            incident: Incident {
                owner: UserId { client: 1, user: 0 },
                category: Category::MedicalAssistance,
                zone: 0,
                location: Point { x: 1, y: 1 },
                severity: 3,
                needs: Capability::Medical,
                reported_at_ms: 0,
                ttl_ms: 60_000,
            },
            executor,
            term: 1,
            plan: Plan {
                responder,
                cost: 7,
                priority: 300,
            },
            age_ms: 4,
            assigned_at_ms: 1_000,
        })
    }

    fn with_responders(ids: &[ResponderId]) -> CloudState {
        let mut s = CloudState::new();
        s.apply(
            1,
            &Command::RegisterResponders {
                responders: ids.iter().map(|id| responder(*id)).collect(),
            },
        );
        s
    }

    #[test]
    fn a_sample_is_part_of_the_free_list_and_differs_by_salt() {
        let mut state = CloudState::default();
        let responders: Vec<Responder> = (0..1600)
            .map(|id| Responder {
                id,
                zone: 0,
                location: Point { x: 0, y: 0 },
                capability: Capability::Medical,
            })
            .collect();
        state.apply(1, &Command::RegisterResponders { responders });
        let (a, b) = (
            state.free_responders_part(sample_mix(1), 100),
            state.free_responders_part(sample_mix(2), 100),
        );
        assert_eq!(a.len(), 100);
        assert_ne!(a, b);
        assert_eq!(a, state.free_responders_part(sample_mix(1), 100));
    }

    #[test]
    fn first_commit_wins() {
        let mut s = with_responders(&[1, 2]);
        let Outcome::Committed(first) = s.apply(2, &proposal(10, 1, Some(1))) else {
            panic!("first proposal must commit");
        };
        assert_eq!(first.executor, 1);
        assert_eq!(first.log_index, 2);

        // A second executor's plan for the same request is discarded, whatever it planned.
        assert_eq!(
            s.apply(3, &proposal(10, 2, Some(2))),
            Outcome::Duplicate(first.clone())
        );
        assert_eq!(s.result(&rid(10)), Some(&first));
        assert_eq!(s.responder(2).unwrap().held_by, None);
        assert_eq!(s.counters().committed, 1);
        assert_eq!(s.counters().duplicates, 1);
    }

    #[test]
    fn a_plan_that_lost_its_responder_is_chosen_again_the_same_on_every_copy() {
        let mut a = with_responders(&[1, 2]);
        a.apply(2, &proposal(10, 1, Some(1)));
        let mut b = a.clone();
        let Outcome::Committed(done) = a.apply(3, &proposal(11, 2, Some(1))) else {
            panic!("a plan that lost its responder must commit with another");
        };
        assert_eq!(done.plan.responder, Some(2));
        assert_eq!(a.responder(2).unwrap().held_by, Some(rid(11)));
        assert_eq!(a.responder(1).unwrap().held_by, Some(rid(10)));
        assert_eq!(a.counters().repicked, 1);
        assert_eq!(a.counters().stale, 0);
        b.apply(3, &proposal(11, 2, Some(1)));
        assert_eq!(a.digest(), b.digest());
    }

    #[test]
    fn a_plan_that_lost_its_responder_commits_nobody_when_none_is_free() {
        let mut s = with_responders(&[1]);
        s.apply(2, &proposal(10, 1, Some(1)));
        let Outcome::Committed(done) = s.apply(3, &proposal(11, 2, Some(1))) else {
            panic!("it must still commit");
        };
        assert_eq!(done.plan.responder, None);
        assert_eq!(s.responder(1).unwrap().held_by, Some(rid(10)));
    }

    /// What lets a node answer after three stale plans (D220): with every responder held, a plan that
    /// names nobody still commits, and it holds nothing.
    #[test]
    fn plan_naming_nobody_commits_when_every_responder_is_held() {
        let mut s = with_responders(&[1]);
        s.apply(2, &proposal(10, 1, Some(1)));
        let Outcome::Committed(done) = s.apply(3, &proposal(11, 2, None)) else {
            panic!("a plan naming nobody must commit");
        };
        assert_eq!(done.plan.responder, None);
        assert_eq!(s.responder(1).unwrap().held_by, Some(rid(10)));
        assert_eq!(s.counters().stale, 0);
    }

    #[test]
    fn plan_for_an_unknown_responder_is_stale() {
        let mut s = with_responders(&[1]);
        assert!(matches!(
            s.apply(2, &proposal(10, 1, Some(9))),
            Outcome::Stale {
                reason: StaleReason::UnknownResponder,
                ..
            }
        ));
        assert_eq!(s.counters().stale, 1);
    }

    #[test]
    fn plan_without_responder_commits_without_holding() {
        let mut s = with_responders(&[1]);
        assert!(matches!(
            s.apply(2, &proposal(10, 1, None)),
            Outcome::Committed(_)
        ));
        assert_eq!(s.free_responders().len(), 1);
    }

    #[test]
    fn release_only_frees_the_holder_and_is_idempotent() {
        let mut s = with_responders(&[1]);
        s.apply(2, &proposal(10, 1, Some(1)));
        let release = |request| Command::ReleaseResponder {
            responder: 1,
            request,
        };
        s.apply(3, &release(rid(99)));
        assert_eq!(s.responder(1).unwrap().held_by, Some(rid(10)));
        s.apply(4, &release(rid(10)));
        assert_eq!(s.responder(1).unwrap().held_by, None);
        s.apply(5, &release(rid(10)));
        assert_eq!(s.counters().released, 1);
        assert_eq!(s.free_responders().len(), 1);
    }

    #[test]
    fn registering_again_keeps_assignments() {
        let mut s = with_responders(&[1, 2]);
        s.apply(2, &proposal(10, 1, Some(1)));
        s.apply(
            3,
            &Command::RegisterResponders {
                responders: vec![responder(1), responder(3)],
            },
        );
        assert_eq!(s.responder(1).unwrap().held_by, Some(rid(10)));
        assert_eq!(s.responder_count(), 3);
    }

    #[test]
    fn same_log_same_digest_different_log_different_digest() {
        let log = [
            proposal(1, 1, Some(1)),
            proposal(2, 2, Some(1)),
            proposal(1, 3, None),
        ];
        let replay = |order: &[usize]| {
            let mut s = with_responders(&[1, 2]);
            for (i, k) in order.iter().enumerate() {
                s.apply(i as u64 + 2, &log[*k]);
            }
            s
        };
        let a = replay(&[0, 1, 2]);
        let b = replay(&[0, 1, 2]);
        let c = replay(&[1, 0, 2]);
        assert_eq!(a, b);
        assert_eq!(a.digest(), b.digest());
        assert_ne!(a.digest(), c.digest());
        assert_eq!(a.last_index(), 4);
    }

    #[test]
    fn a_commit_keeps_the_proposals_age_and_time() {
        let mut s = with_responders(&[1]);
        let Outcome::Committed(result) = s.apply(2, &proposal(10, 1, Some(1))) else {
            panic!("the proposal must commit");
        };
        assert_eq!((result.age_ms, result.assigned_at_ms), (4, 1_000));
        assert_eq!(s.result(&rid(10)), Some(&result));
    }

    #[test]
    fn status_at_follows_the_hold_through_release() {
        let mut s = with_responders(&[1]);
        assert_eq!(s.status_at(&rid(10), 1_000), None);
        s.apply(2, &proposal(10, 1, Some(1)));
        assert_eq!(s.status_at(&rid(10), 1_000), Some(IncidentStatus::Assigned));
        // A release for someone else changes nothing.
        s.apply(
            3,
            &Command::ReleaseResponder {
                responder: 1,
                request: rid(99),
            },
        );
        assert_eq!(s.status_at(&rid(10), 1_000), Some(IncidentStatus::Assigned));
        s.apply(
            4,
            &Command::ReleaseResponder {
                responder: 1,
                request: rid(10),
            },
        );
        assert_eq!(s.status_at(&rid(10), 1_000), Some(IncidentStatus::Resolved));
        // The responder going out again for another request does not undo that.
        s.apply(5, &proposal(11, 1, Some(1)));
        assert_eq!(s.status_at(&rid(10), 1_000), Some(IncidentStatus::Resolved));
        assert_eq!(s.status_at(&rid(11), 1_000), Some(IncidentStatus::Assigned));
    }

    #[test]
    fn reading_status_changes_neither_state_nor_digest() {
        let mut s = with_responders(&[1]);
        s.apply(2, &proposal(10, 1, None));
        let before = s.clone();
        // Past the deadline, the same record reads differently and nothing has moved.
        assert_eq!(
            s.status_at(&rid(10), 1_000),
            Some(IncidentStatus::Unassigned)
        );
        assert_eq!(
            s.status_at(&rid(10), 1_000_000),
            Some(IncidentStatus::Expired)
        );
        assert_eq!(s, before);
        assert_eq!(s.digest(), before.digest());
    }

    /// Commits one nobody-sent report for each (client, seq), at indexes from 2.
    fn with_results(ids: &[(u64, u64)]) -> CloudState {
        let mut s = CloudState::new();
        for (i, (client, seq)) in ids.iter().enumerate() {
            let Command::CommitResult(mut p) = proposal(*seq, 1, None) else {
                panic!("proposal() builds a CommitResult");
            };
            p.request = RequestId {
                client: *client,
                seq: *seq,
            };
            s.apply(i as u64 + 2, &Command::CommitResult(p));
        }
        s
    }

    fn row_ids(rows: &[IncidentView]) -> Vec<(u64, u64)> {
        rows.iter().map(|r| (r.id.client, r.id.seq)).collect()
    }

    #[test]
    fn rows_of_one_client_come_newest_first_up_to_the_limit() {
        let s = with_results(&[(3, 1), (3, 2), (3, 3), (3, 4)]);
        let rows = s.incident_rows(
            &IncidentQuery::OfClient {
                client: 3,
                limit: 2,
            },
            1_000,
            200,
        );
        assert_eq!(row_ids(&rows), vec![(3, 4), (3, 3)]);
    }

    #[test]
    fn a_client_query_never_returns_more_than_the_cap() {
        let ids: Vec<(u64, u64)> = (0..MAX_INCIDENT_ROWS as u64 + 5).map(|s| (3, s)).collect();
        let s = with_results(&ids);
        let rows = s.incident_rows(
            &IncidentQuery::OfClient {
                client: 3,
                limit: u32::MAX,
            },
            1_000,
            200,
        );
        assert_eq!(rows.len(), MAX_INCIDENT_ROWS as usize);
    }

    #[test]
    fn a_higher_client_id_does_not_hide_a_lower_one() {
        let s = with_results(&[(1, 5), (2, 6), (3, 7), (3, 8), (3, 9)]);
        let of = |client| {
            let query = IncidentQuery::OfClient { client, limit: 2 };
            row_ids(&s.incident_rows(&query, 1_000, 200))
        };
        assert_eq!(of(1), vec![(1, 5)]);
        assert_eq!(of(2), vec![(2, 6)]);
        assert_eq!(of(3), vec![(3, 9), (3, 8)]);
        assert_eq!(of(4), Vec::<(u64, u64)>::new());
    }

    #[test]
    fn a_row_shows_the_record_and_its_status() {
        let mut s = with_responders(&[1]);
        s.apply(2, &proposal(10, 2, Some(1)));
        let one = IncidentQuery::One(rid(10));
        let rows = s.incident_rows(&one, 1_000, 200);
        let [row] = rows.as_slice() else {
            panic!("expected one row, got {rows:?}");
        };
        assert_eq!(row.id, rid(10));
        assert_eq!(row.incident.severity, 3);
        assert_eq!(row.status, IncidentStatus::Assigned);
        assert_eq!(row.responder, Some(1));
        assert_eq!(row.priority, 300);
        assert_eq!(row.executor, 2);
        assert_eq!((row.age_ms, row.assigned_at_ms), (4, 1_000));
        assert_eq!(row.expires_at_ms, Some(1_600));
        assert_eq!(row.log_index, 2);
        assert!(
            s.incident_rows(&IncidentQuery::One(rid(11)), 1_000, 200)
                .is_empty()
        );
    }

    fn release(responder: ResponderId, seq: u64) -> Command {
        Command::ReleaseResponder {
            responder,
            request: rid(seq),
        }
    }

    #[test]
    fn a_group_gives_the_same_state_and_digest_on_two_copies() {
        let group = CommandGroup(vec![
            proposal(1, 1, Some(1)),
            proposal(2, 2, Some(1)),
            release(1, 1),
            proposal(3, 3, Some(1)),
            proposal(4, 1, None),
        ]);
        let mut a = with_responders(&[1, 2]);
        let mut b = with_responders(&[1, 2]);
        let from_a = a.apply_group(2, &group);
        let from_b = b.apply_group(2, &group);
        assert_eq!(from_a, from_b);
        assert_eq!(a, b);
        assert_eq!(a.digest(), b.digest());
        assert_eq!(a.last_index(), 2);
        assert_eq!(from_a.len(), 5, "one outcome per command, in order");
        assert!(matches!(from_a[0], Outcome::Committed(_)));
        // Its responder went to the first command, so it is chosen again at apply (D241).
        assert!(matches!(from_a[1], Outcome::Committed(_)));
        assert_eq!(from_a[2], Outcome::Applied);
        assert!(matches!(from_a[3], Outcome::Committed(_)));
    }

    #[test]
    fn a_group_is_the_same_as_its_commands_one_after_another_at_one_index() {
        let commands = vec![
            proposal(1, 1, Some(1)),
            release(1, 1),
            proposal(2, 2, Some(1)),
        ];
        let mut grouped = with_responders(&[1]);
        let outcomes = grouped.apply_group(2, &CommandGroup(commands.clone()));
        let mut single = with_responders(&[1]);
        let one_by_one: Vec<_> = commands.iter().map(|c| single.apply(2, c)).collect();
        assert_eq!(outcomes, one_by_one);
        assert_eq!(grouped, single);
    }

    #[test]
    fn the_order_inside_a_group_changes_the_digest() {
        let first = proposal(1, 1, Some(1));
        let second = proposal(2, 2, Some(1));
        let mut a = with_responders(&[1]);
        a.apply_group(2, &CommandGroup(vec![first.clone(), second.clone()]));
        let mut b = with_responders(&[1]);
        b.apply_group(2, &CommandGroup(vec![second, first]));
        assert_ne!(a.digest(), b.digest());
    }

    #[test]
    fn results_of_one_group_share_its_log_index() {
        let mut s = with_responders(&[1, 2]);
        let outcomes = s.apply_group(
            7,
            &CommandGroup(vec![proposal(1, 1, Some(1)), proposal(2, 1, Some(2))]),
        );
        for outcome in &outcomes {
            let Outcome::Committed(result) = outcome else {
                panic!("expected a commit, got {outcome:?}");
            };
            assert_eq!(result.log_index, 7);
        }
    }

    #[test]
    fn a_command_in_a_group_is_idempotent() {
        // Inside one group: the retry of a result gets the winner, and a second release does nothing.
        let mut s = with_responders(&[1, 2]);
        let outcomes = s.apply_group(
            2,
            &CommandGroup(vec![
                proposal(1, 1, Some(1)),
                proposal(1, 2, Some(2)),
                release(1, 1),
                release(1, 1),
            ]),
        );
        let Outcome::Committed(winner) = &outcomes[0] else {
            panic!("the first proposal must commit");
        };
        assert_eq!(outcomes[1], Outcome::Duplicate(winner.clone()));
        assert_eq!(s.counters().released, 1);
        assert_eq!(s.free_responders().len(), 2);

        // The whole group again, as after a leader change: nothing moves.
        let (results, free) = (s.result_count(), s.free_responders());
        let again = s.apply_group(
            3,
            &CommandGroup(vec![proposal(1, 1, Some(1)), release(1, 1)]),
        );
        assert_eq!(again[0], Outcome::Duplicate(winner.clone()));
        assert_eq!(s.result_count(), results);
        assert_eq!(s.free_responders(), free);
        assert_eq!(s.counters().committed, 1);
        assert_eq!(s.counters().released, 1);
    }

    #[test]
    fn survives_serialization() {
        let mut s = with_responders(&[1, 2]);
        s.apply(2, &proposal(10, 1, Some(1)));
        let bytes = bincode::serialize(&s).unwrap();
        let back: CloudState = bincode::deserialize(&bytes).unwrap();
        assert_eq!(back, s);
        assert_eq!(back.digest(), s.digest());
    }
}
