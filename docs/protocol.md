# Protocol

Messages, encodings and timers. The source of truth is [src/proto.rs](../src/proto.rs) and
[src/config.rs](../src/config.rs); this page explains them. Change both in the same PR, with a
design-log entry (see AGENTS.md). Sequence diagrams for every flow that uses these messages are in
[architecture.md](architecture.md), and the reasons behind each choice are in
[design-log.md](design-log.md).

## Connections and framing

Each node has two port numbers from the config:

| Port               | Who uses it        | Pattern                                               |
|--------------------|--------------------|-------------------------------------------------------|
| `peer_addr`, TCP   | other nodes        | tarpc remote calls (`proto::PeerRpc`), many in flight (D119) |
| `client_addr`, UDP | client middleware  | tarpc remote calls (`proto::ClientRpc`), messages to one address combined in one UDP packet within 20 ms and squeezed, with no trace context (D167, D170, D236, D254, D255, D246) |
| `client_addr`, TCP | `ctl` and the frontend's status polls | the same trait through tarpc, so a lost silence order cannot vanish (D168) |

On TCP, every frame is a 4-byte big-endian length followed by the body (`tokio_util` `LengthDelimitedCodec`), at most 16 MiB
(`MAX_FRAME_BYTES`): a tarpc message in tarpc's bincode format. Malformed frames close the connection. `TCP_NODELAY` is on for every
connection, and small messages are combined in the code (D247, D248, D251), and frames are squeezed (D255).

One UDP packet is one tarpc message, encoded with `proto::encode`: bincode with varint integers and no trailing bytes, at
most 1,400 bytes (`MAX_DATAGRAM_BYTES`). A bad UDP packet, an ICMP error or a failed send counts as a lost message: no error ever
reaches tarpc, because it would end every call on that channel (D170). The largest report and answer fit, and a test holds that.

**Reconnecting, between nodes only.** A node connects to a peer lazily on the first call and reuses the connection.
If a connect fails (refused, or not done before the call's deadline), every call to that peer
fails at once with `TransportError::Backoff` until `2 × raft_heartbeat_ms` has passed; then the
next call connects again. The node logs `peer_unreachable` once when the outage starts and
`peer_reconnected { down_ms }` when a connect succeeds (D89–D92). A silent peer does not
trigger this: its listener stays up, so connects succeed and calls time out instead.

## Client protocol

Reports travel through tarpc over UDP (`ClientRpc::submit`). The picture is one attempt:

```
client middleware               every node
  │── submit(report) ────────────▶│  (one tarpc call per node, one UDP packet each)
  │                               │  the winner plans, Raft makes the result final, then the winner answers
  │◀─────── one UDP packet ───────│  (the first answer wins)
  │── cancel ────────────────────▶│  (to each node whose call is still open)
```

This send to all the nodes is the group send, and the application does not know it happens: it makes one `submit` call, and
`MeshClient::group_send` makes the copies. Each user program holds its own `MeshClient` (D210, and [architecture.md](architecture.md) section 5.1a).

- `ClientRequest { id, attempt, age_ms, incident }`. `id = (client, seq)` is unique per user program.
  A retry reuses `id` and increments `attempt`. `age_ms` is how old the report is at this send: one wall-clock
  difference at submit, then a monotonic clock, all on the client. A node judges "too old" from it, so that decision
  never compares two PCs' clocks (D143). Client IDs are given out as in D184: 1 to 9 by hand, 11 to 13 frontends, 21
  to 23 zone feeds (Phase 2), five-digit IDs from `scripts/start-users.sh`, and six-digit IDs for a frontend's programs.
- The client resends with the same ID up to `client_max_retries` times. The wait starts at
  `client_retry_ms` and doubles up to `client_retry_max_ms`, with ±20% random jitter (D52).
- `ClientReply { id, from, body }`, as `submit`'s return. `body` is `Done(CommittedResult)`, `Expired(CommittedResult)`, `Provisional(Plan)` or
  `Rejected(reason)`. Every `Done` or `Expired` answer for one ID carries the same final result, whichever node
  sends it, and the record decides which of the two it is.
- `Expired(CommittedResult)` means the report was too old to plan: `age_ms >= ttl_ms` when it reached the node that would
  plan it, so nobody was sent. It becomes final like any result. **It is an answer: a client must stop waiting when it
  gets one.** A client that ignored it would retry for 30 s and give up on a report the cloud had decided about (D143).
- `Provisional(Plan)` comes only from a node in degraded mode: every peer suspected for
  `degraded_after_ms` (D120, D121). It is not final. The client takes it at once if no `Done` came and
  reports `provisional: true` (D123). A retry gets the same plan. The node replays the result through
  Raft when a peer returns, and the first plan to become final wins, so the record can differ; clients are not told (D122).
- A lone node applies the same too-old rule, and its answer is still `Provisional`, with nobody on the plan. Once replayed,
  the record answers `Expired` to a retry.
- A node that already has a final result for an ID answers a retry straight from its state.

**A call's life (D169).** `MeshClient` holds one stub and one unconnected UDP socket per node, shared by all users in the program.
Each attempt adds one call per node to one set, and every call has the same deadline, 1.2 × the sum of all waits (36 s at the
defaults). Calls from earlier attempts stay open, so a late answer still counts. A node that cannot answer sends nothing: the call
stays open until the client's cancel or its deadline (D36). Returning from `submit` sends one cancel per call still open. A
first-attempt answer is 3 report copies, 1 answer and 2 cancels. Nothing on this path holds a connection, so a node that returns
on its address just answers.

**Channels.** A node splits UDP packets by source address into one tarpc channel per user program. A program with no traffic for 60 s
loses its channel, because UDP has no close. So channels are programs, not clients: do not count them as clients.

**Loss.** A copy lost on the way to one node costs nothing if another node answers. All three lost, or the one answer lost, costs one
wait of about 2 s. A lost cancel parks a call on the node for up to 36 s (D173). `udp_counters` counts all of it (D172).

## Control protocol (`ctl`, and the frontend's status polls)

Calls on the same trait, `ClientRpc`, through tarpc over TCP on the client port (D168, D175). Control methods skip the fault gate
on both transports (D23, D174). `ctl` builds a `ControlRequest`, and `client::control` maps it to a method.

| Method                     | Effect                                             | Reply             |
|----------------------------|----------------------------------------------------|-------------------|
| `status()`                 | none. `ctl status` also calls it over UDP, up to 3 tries in 2 s, and prints `node N: udp ok` or `node N: udp no answer` under its table, so a closed port shows (D168) | `Status(NodeStatus)`, whose last field is `members`, this node's who's-alive list (D155) |
| `incidents(query)`         | none. `One(id)` reads one record; `OfClient { client, limit }` reads that client's newest first, at most 20 | `Incidents { node: NodeStatus, rows: Vec<IncidentView> }`. Control skips the gate, so a silent or returning node answers too: discard its rows unless `node.serving && !node.silenced` (D145) |
| `silence(ms)`              | drop all peer and client traffic for `ms` (1 to 20000) | `Done`, or `Error` if `ms` is out of range, the node is already silent (D74), or fault injection is disabled (D77) |
| `skew_load(extra_work)`    | set this node's planner work per report. It replaces `plan_work`, so to put a node back set it to `plan_work` again (D205) | `Done`            |

## Peer protocol

Nodes call each other through the tarpc service `proto::PeerRpc` (D119). A connection carries many
calls at once, and answers may come back in any order. Each method takes `from` and `term`, the
sender's current Raft term, and has a deadline, which holds even for a call tarpc could not write because the socket is full
(D150). A leader stepping aside sends nothing new: it reads the bids it already receives, and only stops sending (D218). A connection whose calls have gone unanswered for
5 s is replaced. In the code, `PeerEnvelope { from, term, body }` names a call, and each body below
maps to one method.

| Body                         | Sent by                    | Reply                              |
|------------------------------|----------------------------|------------------------------------|
| `Raft(AppendEntries)`        | leader                     | `AppendEntries(Result<..>)`        |
| `Raft(Vote)`                 | candidate                  | `Vote(Result<..>)`                 |
| `Raft(InstallSnapshot)`      | leader, never sent, as snapshots are off (`SnapshotPolicy::Never`) | `InstallSnapshot(Result<..>)`      |
| `Propose(Command)`           | follower, to the leader    | `Proposed(Result<Outcome, ProposeError>)`. One command. The leader puts it in the same queue as its own proposals (D133) |
| `FaultBid(FaultBid { round, ticket, ms })` | every node that may bid, to the group (D158) | `Ack`. Only `Ack` means the peer holds it. A bid from an older term gets `StaleTerm` and is dropped. No retry |
| `ReadIndex`                  | returning node, to the leader | `ReadIndex(Result<Option<u64>, ProposeError>)`: the larger of the leader's final index and its first log line of the term, confirmed by a majority, or `NotLeader { leader }` (D76). Everything final before the question is at or below the answer, but the answer itself may not be final yet, so a waiting node asks again after 1 s and keeps the lowest answer (D135) |
| `Bid(Bid { request, attempt, score })` | every serving node, to the peers on its who's-alive list, not waited for (D104, D154) | `Ack`. Each report and attempt has its own round (D84) |
| `Heartbeat`                  | every node, to every configured peer, on its who's-alive list or not (D154) | `Ack`                              |

**Term rule.** A receiver drops a non-Raft message whose `term` is lower than its own and
answers `StaleTerm { current }`. Raft RPCs are always passed to openraft, which rejects stale
leaders itself and must answer so they step down.

**Fault election.** A round closes on a node only when it holds a bid from every node in `config.cluster.nodes`, whatever its who's-alive list says, and its own
send has finished. The first bid per node stands. A round at or below the highest one this node has left, or below the one in progress, is late and changes
nothing. A higher round replaces the one in progress. Highest ticket wins, ties to the lower node ID, and the winner uses the `ms` in its own bid. `ticket` is
in `0..1_000_000`. `round` is a local counter, not saved. Nothing about a round goes in the log.

**Silence.** A silent node's methods never return, and it fails every outgoing call at once.
The caller sees its deadline pass.

**Peers and roles.** The nodes are peers. Who is the client and who is the server holds only for one call (D212).

## Group communication

The client's send to all the nodes, above, is the group send. `CloudGroup` (`node/group.rs`) is one node's who's-alive list of the cloud nodes as a
group: it holds the membership, and sends between nodes follow it. It adds no message: bids, fault bids and heartbeats are the messages above.

| Call | Addressed to | Used by |
|------|--------------|---------|
| `send(timeout, body)` | the peers on this node's who's-alive list | bids, combined for 10 ms as `Bids` (D247, D256), and fault bids |
| `probe(timeout, body)` | every configured peer | peer heartbeats |
| `send_ordered(command)` | every copy, in one order, through Raft | the incident service, responder release, campus loading, degraded replay |

`send` and `probe` read the sender's term themselves and return each addressed peer's answer. `Ok(Ack)` was delivered, and only this counts.
`Ok(StaleTerm)` was answered but dropped by the term rule. `Err(Timeout)` and `Err(Closed)` are unknown. `Err(Backoff)`, `Err(Connect)`
and `Err(Silenced)` were never sent. Neither retries, and neither orders anything. `send_ordered` is one Raft proposal: `Ok` means final and applied on the leader, and `Err` means unknown. A follower gets its `Ok` from the leader, so it can hold the answer before it has applied that log line itself.

The who's-alive list starts with every configured node. A peer leaves after `degraded_after_ms` of unbroken suspicion and returns as soon as it is
heard. A node never removes itself. While a node is silent, its list stays as it was. Each change logs `group_view { view, members }`, and so does the
first list, after `started`. `view` counts this process's changes from 1, so it means nothing across nodes or restarts.

## Raft log file

With `storage.dir` set, each node writes `node-<id>.wal` before it acknowledges anything to openraft
(D118). A record is a 4-byte big-endian length, an 8-byte FNV-1a checksum and a body encoded with
`proto::encode`: `Vote`, `Committed`, `Append`, `Truncate` or `Purge`. Only `Committed` is written without a save.

A new field in `Command` changes this file's format. An old log still has good checksums but no longer decodes, so it is
cut at its first report with only a warning: after such an upgrade, wipe `storage.dir` on all three nodes. D133 changed it too,
when a log line became a group of commands.

## Raft log

The payload of a log line is `CommandGroup`, a list of `Command`s applied in order at that line's log index. Applying it
yields a list of `Outcome`s, one per command, in order, which is the response to `client_write`. A blank or membership log line
yields none. Results of one group share a `log_index` (D133).

| Command                                   | Effect                                                                 | Outcome |
|-------------------------------------------|------------------------------------------------------------------------|---------|
| `RegisterResponders { responders }`       | adds unknown responders; known ones are untouched. Any serving node proposes it at start until its state holds responders, so a log can hold several (D164) | `Applied` |
| `CommitResult(ResultProposal)`            | the first result per report ID wins and holds its responder               | `Committed`, `Duplicate(winner)` or `Stale` |
| `ReleaseResponder { responder, request }` | frees the responder if `request` holds it. Proposed by the node that planned after the service time, by other nodes after twice that (D39) | `Applied` |
| `PresenceRegister { record, lease }` | puts the user's record in the directory, or replaces it; a zone move is a register with the new zone. A lower incarnation than the one held is refused (D282, D286). One whose lease plus grace is already over at the log clock is not put in, since it would only be removed again (D454) | `Presence(Registered)`, `Presence(Superseded)` or `Presence(Unknown)` |
| `PresenceRenew { user, incarnation, lease }` | extends the lease of a live or late record at this incarnation (D285) | `Presence(Renewed)` or `Presence(Unknown)` |
| `PresenceDeregister { user, incarnation, at_ms }` | removes the record if it is at this incarnation | `Presence(Deregistered)` or `Presence(Unknown)` |
| `PresenceTick { at_ms }` | moves the directory's log clock and drops what ran out of grace (D281) | `Presence(Ticked { expired })` |
| `OfferResource { offer }` | records the offer, or replaces the provider's own offer at the same ID (D371) | `Claim(Offered { capacity })` |
| `ClaimResource { resource, claimant, quantity, speculative, at_ms }` | claims `quantity` units, up to the offer's capacity, in log order (D374, D376) | `Claim(Claimed { token })`, `Claim(Refused { available })`, `Claim(Reconciling { token })` or `Claim(Unknown)` |
| `ReleaseClaim { resource, claimant, token }` | gives up the claim held under `token`; a stale token is a no-op (D375); then grants, in log order, the waiting reconciliation entries the freed units fit (D382) | `Claim(Released { granted })` or `Claim(StaleRelease)` |
| `ResolveReconciliation { resource, resolver, token, winner }` | settles the entry named `token`, only if `resolver` is the offer's owner (D378) | `Claim(Resolved { winner })`, `Claim(NotOwner)` or `Claim(Unknown)` |

**The presence directory's clock (D281).** Every presence command carries the proposing node's wall-clock time (`at_ms`, in
`PresenceLease` for register and renew). The directory keeps the highest one applied as its log clock and never moves it back.
A lease runs from its command's `at_ms` for `lease_ms` (live, found by `discover`), then `grace_ms` more (late: hidden, still
renewable), then the record is gone, on every node at the same log position (D285). `lease_ms` and `grace_ms` are copied from
the proposing node's `[presence]` config into the command, so the log decides them (D284). Every presence outcome carries its
`log_index`, and the `commit` event logs it (D283).

A plan whose responder is held by another report is chosen again at apply, the same way on every node (D241). `Stale` means the plan's responder is unknown. Nothing is recorded,
and the winner plans again with fresh state. After 3 stale plans it makes a plan with nobody on it final, which cannot be stale, and
answers from what becomes final (D220).

Applying any command twice changes nothing, so a proposal retried after a leader change is harmless.

## Incidents, status and priority

An `Incident` holds `owner` (`UserId { client, user }`), `category`, `zone`, `location`, `severity` (1 to 5), `needs`,
`reported_at_ms` and `ttl_ms`. Its ID is the report's ID, a `RequestId` (D140). A `CommittedResult` adds `executor`, `term`, `plan`,
`age_ms`, `assigned_at_ms` and `log_index`.

**Times.** `reported_at_ms` is on the client's clock and `assigned_at_ms` on the clock of the node that planned. **Never subtract one from the
other:** `age_ms` is the report's age, measured on the client. `expires_at_ms` in `IncidentView` is `assigned_at_ms +
severity × service_ms_per_severity`, or nothing if nobody was sent. It is the planned end, not an enforced one: a backup
node releases at twice that time, a failed release restarts the wait, and a replayed plan's hold starts when the replay becomes
final (D144).

**Status** is worked out on read, in no `Command` or `Outcome` (D142):

| The record | Reads |
|------------|-------|
| a responder was sent and is still held | `Assigned` |
| a responder was sent and its release is final | `Resolved` |
| nobody sent, and `age_ms >= ttl_ms` in the record | `Expired`, on any clock |
| nobody sent, and the reader's clock is at or past `assigned_at_ms + ttl_ms - age_ms` | `Expired`. A read rule: no log line, and a clock stepped back turns it back |
| nobody sent, otherwise | `Unassigned` |
| a lone node's answer, on the client only | `Provisional` |

`Submitted.status` in the client middleware is the status when the answer was given. It needs no clock and no state, so a retry after
the release still reads `Assigned`. To see `Resolved`, read `Incidents`.

**Priority.** `Plan.priority` is an integer in priority points, higher is more urgent, worked out by the planner (D148).
It never changes who is sent, and nothing is ordered by it. 0 means the report was too old to plan.

| Factor | Points | Range |
|--------|--------|-------|
| severity | 100 per point of severity | 100 to 500 |
| age, as D95 gives it to the planner | 1 per 50 ms | 0 to 400 |
| distance to the responder | 1 per 10 m; nobody sent counts as the top | 0 to 100 |
| availability | 100 / (free responders of any capability + 1) | 0 to 100 |
| capability | 100 if no free responder has the needed capability | 0 or 100 |

So severity 4, 1 s old, with a matching responder 300 m away and 9 free, scores 400 + 20 + 30 + 10 + 0 = 460.

## A report's life

1. The client middleware calls `submit` on every node, one UDP packet each. Every serving node receives it.
2. If a result is already final for the ID, any node answers with it.
3. Assignment picks one winner: the lowest bid, or the leader under `leader-dispatch`. A node that lost stands by, and plans if the winner is suspected, or past its backstop, with nothing final yet (D42, D110).
4. The winner plans on its worker pool from its own copy of the state, and works out the priority. If the report's
   `age_ms` has reached its `ttl_ms`, it does not plan: the plan is nobody, cost 0, priority 0, with no worker job (D143). A full
   worker pool refuses the job, logs `overloaded`, and nothing is sent to the client (D48, D138).
5. The winner proposes `CommitResult`. A follower that knows the leader forwards it straight away with `Propose`. On the leader it
   goes into the queue in front of Raft: one write in flight, and one write carries a group of up to 2000 commands of what waited, in one log line and one save (D133).
6. After the log line is final and the leader has applied it, the winner answers with the first result to become final: `Expired` if that record was too
   old on arrival, otherwise `Done`. A node that is not serving at that moment stays quiet and the client's retry gets the
   result from a serving node (D136).
   A node in degraded mode skips steps 3 and 5 and answers `Provisional` straight after planning (D120).
7. If the client middleware hears nothing within `client_retry_ms`, it calls again with the same ID, leaving the earlier calls open.
8. The first answer ends the submit, and the client middleware cancels the calls still open. That stops the wait on the node, not its
   work (D169).

## Errors, and what each caller sees

| Error | Raised by | What the caller does |
|-------|-----------|----------------------|
| `ProposeError::NotLeader { leader }` | a node that does not lead, answering `Propose` or `ReadIndex`. Writes held by a leader stepping aside get this when the hold ends, if the leader has changed (D218) | retries at the hinted leader until its deadline (D26) |
| `ProposeError::Timeout` | no leader made the proposal final before the deadline | the node stays quiet and the client's retry takes over (D36) |
| `ProposeError::Fatal(reason)` | consensus stopped | the node stays quiet and logs it |
| `TransportError::Silenced` | an outgoing call on a silent node | never sent. The caller treats it as a failed call |
| `TransportError::Backoff`, `Connect` | a peer that cannot be reached, or is in its cooldown (D89–D92) | never sent. openraft maps these to `Unreachable` (D32) |
| `TransportError::Timeout`, `Closed` | no answer by the call's deadline, or the connection closed | unknown: it may have arrived. Bids and peer heartbeats do not retry. A proposal retries, and that is safe (D27) |
| `TransportError::UnknownPeer`, `Wire` | a node ID not in the config, or a body that does not encode | a bug or a mixed build |
| `Overloaded` | the worker pool, when `threads` are busy and `queue_capacity` jobs wait | logs `overloaded`, no answer, the client's retry takes over (D48, D138) |
| `Outcome::Stale` | the state machine: the plan's responder is held or unknown | the winner plans again, up to 3 plans in all, then makes a plan with nobody on it final and answers (D35, D220) |
| `ClientError::Offline` | `MeshClient`, while offline (D400) | `submit` fails at once; `submit_or_queue` queues instead |
| `ClientError::Outbox(Full)` | `submit_or_queue`, past 10,000 queued reports (D405) | the report is refused; the outbox keeps the rest |
| `ClientError::GaveUp { attempts }` | `MeshClient`, when its retries run out | `submit` returns the error and `client_gave_up` is logged |
| `ClientError::Connect`, `Timeout`, `Closed` | `client::control`, for `ctl` and the frontend's polls | the tool says that node is unreachable |
| A malformed TCP frame | the receiver | the connection closes (D16) |
| A bad UDP packet, an ICMP error or a failed send | the UDP adapter (`node/datagram.rs`) | counted and dropped; no error reaches tarpc, and the client's retry covers it (D170) |
| `ReplyBody::Rejected(reason)` | defined, never sent (D36) | none |

## Leader changes

A leader that stays overloaded goes quiet, and a normal vote picks another (D218). `policy.leader_overload_ratio`, in the timers table, sets what overloaded means. No message and no field on the wire changes. Two events say what happened, on that leader's own log:

- `leader_stepped_aside { term, score, write_us, log_wait_us, save_us, load, peer_scores }`: this leader went quiet. `score` is its mean bid in the last second, `write_us` the mean time one log write took, `log_wait_us` the mean time per proposal with the queue in it, which the rule does not read (D228), `save_us` its mean disk save, `load` what the rule compared, and `peer_scores` the peers' mean bids.
- `leader_step_aside_ended { term, outcome, new_term, new_leader, waited_ms }`: `outcome` is `changed`, `re_elected`, `timed_out` or `stopped`, and `term` is the term it went quiet in.

`raft_io` gains `answered` and `answered_us`, both cumulative: the proposals this node's queue answered, and the time they took from entering it. It also gains `writes_done` and `write_us`: the writes finished, and the time they took with no queueing in them, which is what the rule reads (D228).

## Timers

Defaults from `config.rs`, tuned for a LAN:

| Timer                         | Default      | Meaning                                                   |
|-------------------------------|--------------|-----------------------------------------------------------|
| `raft_heartbeat_ms`           | 50           | the leader's heartbeat setting: an idle leader sends one on each 75 ms tick (1.5 times this, in openraft). Also how long one AppendEntries may take |
| `election_timeout_min_ms`     | 150          | where the first node's vote timer starts. A node's place in the config shifts its range: 150–225, 300–375, 450–525 ms (D115) |
| `election_timeout_max_ms`     | 300          | limits the width of each node's range. openraft's lease is not this key: it is the top of each node's own range, 225, 375 or 525 ms. A follower that knows its leader waits its range plus its lease: 375 to 450, 675 to 750 or 975 to 1050 ms, on a 75 ms tick. So the first follower usually stands after about 0.38 to 0.83 s. A vote refused inside a voter's lease, or a candidate behind on the log, adds to that. FT-2's target is 1 s (D214, D231) |
| `peer_heartbeat_ms`           | 50           | how often each node tells the others it is alive         |
| `bid_window_ms`               | 20           | a bid round closes this long after the report reaches this node |
| `takeover_missed_heartbeats`  | 3            | peer heartbeats missed before a node suspects a peer and the next bidder can take over |
| `client_retry_ms`             | 2000         | the client middleware's first wait for an answer; each later wait doubles |
| `client_retry_max_ms`         | 6000         | longest wait between resends (D52)                        |
| `client_max_retries`          | 5            | resends before the client gives up (about 30 s in total)  |
| `propose_timeout_ms`          | 3000         | a proposal waits at most this long, in the queue, in a write in flight or across leader changes, then fails with `Timeout` (D133) |
| `peer_rpc_timeout_ms`         | 500          | one non-Raft peer call (bid, fault bid, read index). A peer heartbeat waits only `peer_heartbeat_ms`, and a forwarded proposal waits up to `propose_timeout_ms` (D133) |
| `degraded_after_ms`           | 2000         | every peer suspected this long, and a serving node answers provisionally (D121); one peer suspected this long leaves this node's who's-alive list (D153) |
| (derived) reconnect cooldown  | 2 × `raft_heartbeat_ms` | after a failed connect, calls to that peer fail fast this long (D90) |
| (derived) client call deadline | 1.2 × the sum of all waits, 36 s | one per submit (D169) |
| `campus.service_ms_per_severity` | 200       | the node that planned frees a responder after this × severity; other nodes after twice that (D111) |
| `campus.incident_ttl_ms`      | 60000        | how long a client says its reports stay valid. A node refuses an older one. Above the client's retries: 30 s, at most 36 s with jitter (D143). `loadgen --ttl-ms` sets it for one run. 0 is refused in the config |
| `faults.interval_min_ms`      | 30000        | each node waits at least this long, from the end of the last round and any silence it elected; the first to finish calls the next round. Must be >= `silence_max_ms`, or rounds cannot finish. `config/lab.example.toml` ships 100000000 here and in `interval_max_ms`, so no timer fires (D165) |
| `faults.interval_max_ms`      | 60000        | ... and at most this long (random) |
| `faults.silence_min_ms`       | 1000         | shortest silence a node draws                              |
| `faults.silence_max_ms`       | 20000        | longest silence a node draws (at most 20000)               |
| (derived) fault round deadline | 2 × `peer_rpc_timeout_ms` | a node gives up on a round after this, logs a null victim and waits again (D159) |
| `policy.leader_overload_ratio` | 3 | a leader is overloaded at this many times its lowest peer's mean bid. 0 turns the step-aside off, otherwise at least 2 (D218) |
| `policy.leader_overload_for_ms` | 5000 | how long a leader must stay overloaded, without a break, before it steps aside (D218) |
| `policy.leader_overload_cooldown_ms` | 60000 | no step-aside until this long after the last term change or the last try; at least 3000. This is what stops a storm of elections (D218) |
| `presence.lease_ms` | 10000 | a registration or renewal keeps a user discoverable this long on the directory's log clock; clients renew at a third (D284, D320) |
| `presence.grace_ms` | 5000 | after its lease a record is kept this long, hidden but renewable, then removed (D285) |
| `presence.tick_ms` | 1000 | how often the lowest member of a node's view proposes `PresenceTick` while the directory holds records (D281) |

Do not confuse `incident_ttl_ms` with the `hard_ttl` openraft gives one RPC. The deadline on one record is
`assigned_at_ms + ttl_ms - age_ms`, and no timer waits on it.

Fixed values in the code, not config keys, because no experiment varies them:

| Constant | Value | Meaning |
|----------|-------|---------|
| takeover backstop (`takeover.rs::BACKSTOP_MIN`, `BACKSTOP_FACTOR`) | max(1500 ms, 3 × the winner's bid) | a node that lost a round plans anyway if nothing is final by then (D42, D110, D235, D250) |
| `rejoin.rs::NO_LEADER_ELECT_AFTER` | 3 s | a returning node that hears no leader this long may stand itself (D125) |
| `rejoin.rs::ASK_AGAIN_AFTER` | 1 s | how long a returning node waits on one target before it asks the leader again (D135) |
| `rejoin.rs::WAIT_WARNING` | 5 s | how often a node still catching up warns |
| `step_aside.rs::CHECK_INTERVAL` | 1 s | how often a node reads the bids of the last second (D218) |
| `step_aside.rs::QUIET_LIMIT` | 3 s | how long a leader stays quiet waiting for a new leader; the same as `propose_timeout_ms` by default (D218) |
| `step_aside.rs::floor` | 1000 µs, 8 jobs or 500 permille, by score kind | a leader at or below this is never overloaded, so tiny numbers on an idle cluster cannot make a large ratio (D218) |
| `step_aside.rs::WRITE_FLOOR`, `WRITE_SAVES_TENTHS` | 20 ms, 2.5 saves | a leader's mean write time counts only above both, so a slow disk cannot pass for a busy leader (D228) |
| `node/service.rs::MAX_PLAN_ATTEMPTS` | 3 | plans of one report before the winner makes a plan with nobody on it final (D35, D220) |
| `node/mod.rs::CAMPUS_CHECK_INTERVAL` | 200 ms | how often a node checks that the campus is registered, and proposes it if it may (D164) |
| `degraded.rs::REPLAY_INTERVAL`, `REPLAY_BATCH` | 100 ms, 64 | how fast provisional answers are replayed (D122) |
| `transport.rs::STALE_CONNECTION` | 1 s | a peer connection whose calls have gone unanswered this long is replaced (D119) |
| `datagram.rs::CHANNEL_IDLE` | 60 s | a user program with no traffic for this long loses its channel on the node (D170) |
| `datagram.rs::RECEIVE_BUFFER_BYTES` | 8 MiB | every UDP socket asks for this; the kernel caps it at `net.core.rmem_max`, then doubles it (D171) |
| `proto::MAX_DATAGRAM_BYTES` | 1,400 bytes | the largest message, and the largest combined datagram, on UDP, so it is never split on an Ethernet path (D170, D236) |
| `timers.round_ms` | 5 ms | rotating rounds: how often a node starts its next round (D249) |
| `datagram.rs::COMBINE_WAIT` | 10 ms | how long a message on UDP waits for others to the same address. Full datagrams go at the end of a running wait, or sooner (D236, D246) |
| `datagram.rs::COMBINED` | first byte `0xFF` | a datagram of several messages, each after a 2-byte big-endian length. A datagram with one message is that message alone (D236) |
| `transport.rs::MAX_IN_FLIGHT_CALLS`, `CALL_BUFFER` | 20,000, 2,000 | calls in flight and buffered per stub; an open-loop `--rate` above that makes new calls wait (D173) |
| `proposals.rs::GROUP_LIMIT` | 2000 | most commands in one write, so in one log line and one save. One full group must be sent, saved and answered within `raft_heartbeat_ms` (D133, D228, D234) |
| `store.rs::MAX_COMMANDS_PER_MESSAGE` | 4096 | most commands in one AppendEntries, so a catch-up message can finish inside its time limit (D133) |

## The frontend's local page API

Between a browser and the `frontend` program on the same PC. **Not part of the cluster contract:** no node ever sees
it, and it can change without touching `proto.rs` (D197, D198).

HTTP/1.1, one request per connection, no bodies. Values go in the query string; an unknown or repeated parameter gets
400, another path 404, another method 405. Answers are JSON. Report IDs and digests are text, because JavaScript
rounds a number above 2^53.

| Route | Parameters | Answer |
|-------|------------|--------|
| `GET /` | none | the page |
| `GET /api/info` | none | client_id, zones, severities, capabilities, patterns, defaults, limits |
| `POST /api/report` | `zone`, `severity`, `needs`, `who`, `valid_for_s` | waits for the answer: `{ok, request, answered_by, planned_by, responder, responder_zone, responder_capability, cost_m, status, priority, provisional, expired, log_index, term, latency_us, attempts, zone, severity, needs, who, valid_for_s}`; 504 `{ok:false, gave_up:true, error}` after the D52 budget |
| `GET /api/status` | none | `{ok, nodes:[{id, reachable:true, role, term, leader, last_log_index, last_applied, digest, results, responders, silenced, serving, degraded, members} or {id, reachable:false, error}]}` |
| `POST /api/load/start` | `users`, `think_ms`, `duration_s`, `pattern` | `{ok, started, failed, error}`; 400 past a limit |
| `POST /api/load/stop` | none | `{ok, stopping}` |
| `GET /api/load` | none | `{ok, running_users, running_programs, rows:[{client_id, pid, users, think_ms, pattern, state, exit_code, summary}]}`; state is running, stopping, finished, stopped or failed |

Phase 2 panels (Part L, D437–D444):

| Route | Parameters | Answer |
|-------|------------|--------|
| `GET /api/offline` | none | `{ok, offline, queued, held_updates, reconciled:null}` |
| `POST /api/offline/set` | `on` = `true` or `false` | the same; with `false` it waits for the outbox and `reconciled` is `{sent, answered, expired, failed, took_ms}` (D438) |
| `GET /api/directory` | `zone` or `capability`, exactly one | `{ok, nodes:[{node, answered:true, log_index, latency_us, records:[{user, role, zone, peer_addr, capabilities}]} or {node, answered:false, note}], verdict}`: each node asked on its own with `middleware::discover_at`, 2 s each; `verdict` is `ctl discover`'s last line (D437, D443) |
| `POST /api/zone/follow` | `zone` | joins user 1,000,000 + zone of this page, which subscribes it to the zone; answers as `GET /api/zone/updates`; 502 if the join is refused (D439) |
| `GET /api/zone/updates` | none | `{ok, followed:[zones], updates:[{id, from, zone, hops, version, kind, text, received_at_ms}]}`, newest 50 |
| `GET /api/conflicts` | none | `{ok, items:[{resource, provider, seq, owner, incumbent, challenger, token, claimed_at_ms, staged_at_ms, steps, resolved}]}`, newest first: the conflicts this page staged (D444) |
| `POST /api/conflicts/stage` | none | plays scenario 8 with users 2,000,000 + 3n to + 3n + 2 of this page, then answers as `GET /api/conflicts`; 409 while offline or while another staging runs, 502 with `{error, steps}` if a step fails (D444) |
| `POST /api/conflicts/resolve` | `provider`, `seq`, `token`, `winner` = `challenger` or `incumbents` | resolves as the offer's owner, then answers as `GET /api/conflicts`; 404 for a resource this page did not stage (D444) |

Phase 2's demonstration look (Part L, D453): `GET /` is the Phase 2 page, `GET /phase1` the same file in Phase 1's look (only
its `<html data-phase>` differs), and one more route:

| Route | Parameters | Answer |
|-------|------------|--------|
| `POST /api/node/silence` | `node` (an ID in the config), `ms` from 1,000 to 60,000 | `ctl silence` from the page: `{ok:true, node, ms}`; 400 for a bad value, 502 if the node does not answer or refuses |

Two middleware calls serve these panels (D443, D444): `discover_at(addr, query, timeout)` asks one node's directory over TCP,
as `ctl discover` does, and `MeshClient::reconciliations()` lists this client's claims that went into reconciliation when they
were resent on reconnect, with the token the owner resolves them by (at most 256 kept).

`POST /api/report` made while offline answers `{ok, queued:true, request, zone, severity, needs, who, valid_for_s}` (D438). The
Phase 1 zone routes stay gone (D209); following a zone is the publish-subscribe of Part I.

Constants in `bin/frontend.rs`, not config keys, because no experiment varies them: request head 8 KiB, 5 s to send it,
64 connections, status 800 ms per node, 1000 running users, 1500 offered reports a second, 200 ms least think time,
900 s longest duration, 20 running programs, 10 programs per click, 2 s from TERM to kill.

A program's client ID is the frontend's ID x 10000 + n, from 1. Six digits,
because five-digit IDs belong to `scripts/start-users.sh` (D184).

## Rotating rounds (D249)

With `consensus = "rounds"`, no node is elected. Peers exchange `PeerBody::Rounds(RoundsMsg)`:

| Message | From | Answer | Meaning |
|---------|------|--------|---------|
| `Stream { after, through, batches }` | every member, one call at a time per peer | `Have { have }`, after saving | the sender's batches after round `after`, and that its stream covers `through` |
| `Drop { view, target, have }` | a member that finds `target` silent | `Granted`, or `Refused` | go on without `target`. A node promises at most one next view |
| `DropCommit { view, target, cut, batches }` | the same member | `Done` | the stream of `target` ends at `cut`, and these are the batches the receiver lacks |
| `CatchUp { next }` | a returning node | `Entries` | the applied log from entry `next` |
| `Join` | a returning node that has caught up | `Done` | add me. A member puts `RoundControl::Add` in its stream, so all members do it at one place in the order |
| `Applied` | a returning node | `Applied { index }` | how far this node has applied |

All nodes apply batches in the order (round, node ID), up to the lowest round all members have passed. A node's own stream counts only as far as a peer has saved it.

## Changes for failures of more than one node (D261 to D264)

| What | Change |
|---|---|
| `RoundsMsg::CatchUp` | Adds `last: Option<(NodeId, u64)>` |
| `RoundsReply::Entries` | `starts` is now `Vec<(NodeId, u64, u64)>`, and adds `held: Vec<RoundBatch>` |
| `RoundsReply::Joining { total, view }` | New: the answer from a node on its way back |
| `RoundsReply::Diverged` | New: what the asker holds is not a start of this log |
| `LogRecord` | New: `Batch`, `Applied`, `Reset`, the records of a node's log file |
| `Consensus::is_alone` | New: nothing can commit here yet. Always false under Raft |
| `REPLAY_BATCH` | 64 to 2048 |
| `MAX_IN_FLIGHT_CALLS` | 20,000 to 130,000 |
| Retry budget, in `client.rs` | 20% of first sends, floor 200 a second, cap 5,000, start 100 |
| `client_retries_skipped` | New event: retries a client left unsent, as its last log line |

## Offline clients (Phase 2, Part K, D400–D417)

The policy in full: [offline-policy.md](offline-policy.md).

No message changes: a queued report is an ordinary `ClientRequest`, sent later with the ID it was given when it was made.

| Item | What it is |
|------|------------|
| `MeshClient::go_offline` / `go_online` | Close and open the gate inside the client's sockets; nothing is sent or heard while closed (D402) |
| `submit_or_queue` | Online: `submit`. Offline: `Delivery::Queued(id)`, kept in `<metrics.dir>/outbox-client-<id>.jsonl` (D400, D401) |
| Flush | On `go_online`: oldest first, 16 in flight, original IDs; answered and expired reports leave the outbox (D403, D404) |
| Cap | 10,000 queued reports per client (D405) |
| `client_offline`, `client_online` | The outage, with `offline_ms` and the reports `queued` |
| `outbox_queued`, `outbox_sent`, `outbox_flushed` | Each report queued, each sent with `outcome` and `waited_ms`, and each flush with `reconcile_us` (D406) |
| loadgen `--offline-at-s N --offline-for-s M` | Takes the program offline once, N s into the run, for M s |
| `send_peer_or_hold` | `send_peer`, but `Offline`, `GaveUp` or a `busy` ack holds the update: `PeerSend::Held` (D407) |
| Held updates | 100 per peer, 10,000 in all, 300 s from `created_at_ms`; a newer `version` of the same subject replaces an older one (D408, D409) |
| Redelivery | Every `client_retry_ms` while online, and on `go_online`; same update ID, so a resend is at most `Duplicate` (D410) |
| Claims outbox | `claim_resource_or_queue` offline: `<metrics.dir>/claims-client-<id>.jsonl`, resent speculative one at a time on `go_online`, kept until answered; `ClaimDelivery::NotQueued(reason)` if it cannot be written (D414) |
| `claim_queued`, `claims_flushed` | Each claim queued offline, and each flush's counts with `reconcile_us` (D414) |
| Gossip copies | Held like any peer update when the subscriber is away or busy (D415) |
| `peer_update_held`, `peer_update_forwarded`, `peer_update_dropped` | Each held update, delivered with `since_made_ms`, or let go with `reason` (D411) |

## Presence and the P2P link (Phase 2, Part H, D310–D325)

The contract from `part-h-peer-envelope`, the presence agent from `part-h-presence` and the P2P link from `part-h-p2p`. The nodes
answer the presence calls from Part G's directory (`part-g-directory`, D289 to D292); its log commands are in the Raft log table
above (D280 to D288). D325's refusals are gone (D290).

**How a node answers (Part G, `node/directory.rs`).** A node that is not serving stays quiet. `discover` is answered by every
serving node, degraded or not, from its applied directory at the log clock, labelled with its last applied index; a zone's answer
takes one record per program first (D288). `register`, `renew` and `deregister` are proposed by one node only: the member of its
view at `sample_mix(sample_mix(client) ^ user) mod size`; the others stay quiet, as does a node left alone (D287). The proposer
commits, then replies from the outcome: `Registered`/`Renewed` → `Registered { lease_ms, log_index }`, `Unknown` and
`Deregistered` → `Unknown`, `Superseded { held }` → `Rejected("superseded by incarnation N")` (D286). While the directory holds
records, the lowest member of each node's view proposes `PresenceTick` every `presence.tick_ms` (D281). Node events (D292):
`directory_query { zone, capability, records, log_index, latency_us }` for each `discover` answered, and
`directory_write { user, kind, outcome, log_index, latency_us }` for each write this node proposed and committed, `latency_us`
from the call arriving to the commit. Every node that gets a `register` or `deregister` also logs
`directory_seen { user, kind, proposer, log_index, wait_us }` when the change shows in its own directory, `wait_us` from the call
arriving, polled every 2 ms for at most 10 s (D293). Once a second each node logs `directory_state { last_applied, digest,
records, live, clock_ms, expired, superseded, revived }`, `digest` being the directory's own (D294). `ctl discover [--zone z]
[--capability c] [--limit n]` asks every node over TCP and says whether the answers agree (D295).

**Presence calls**, four new `ClientRpc` methods sent to every node like `submit`. They are client traffic: a silenced node
drops them (D324).

| Method | Reply | What it is |
|--------|-------|------------|
| `register(PresenceRecord)` | `PresenceReply` | Put a user in the directory, or update it; a zone move is a new registration (D323) |
| `renew(user, incarnation)` | `PresenceReply` | Extend the lease; `Unknown` means register again (D320) |
| `deregister(user, incarnation)` | `PresenceReply` | Take the user out |
| `discover(PresenceQuery)` | `DiscoverReply` | Who is online, by zone and capability, read from one node's applied state (D321) |

| Type | Fields |
|------|--------|
| `PresenceRecord` | `user`, `role` (`Ordinary`, `VolunteerResponder`, `ResourceProvider`), `zone`, `peer_addr` (`ip:port`), `capabilities`, `incarnation` (program start, unix ms) (D319, D323) |
| `PresenceReply` | `Registered { lease_ms, log_index }`: renew at a third of `lease_ms`; `Unknown`; `Rejected(reason)` (D320) |
| `PresenceQuery` | `zone: Option`, `capability: Option`, `limit` (at most `MAX_DISCOVER_RECORDS` = 16) (D321) |
| `DiscoverReply` | `Found { records, log_index }`; `Rejected(reason)` |

**Client to client**, the tarpc service `P2pRpc` over UDP on each program's peer endpoint (D312, D313). The cloud carries none
of it.

| Item | What it is |
|------|------------|
| `deliver(P2pEnvelope) -> P2pAck` | One update to one program. The ack is the reply: `Accepted`, `Duplicate` or `Refused(reason)`; the sender times the round trip (D314) |
| `P2pEnvelope.id` | `UpdateId { origin: ClientId, seq }`, unique with no coordination; receivers drop IDs they have seen (D315) |
| `from`, `to` | The sending user; one user, or `None` for everyone in `zone` (D322) |
| `zone` | The zone the update is about, used for zone forwarding (Part I) |
| `version`, `created_at_ms` | A higher version replaces a lower one for the same subject; the time is for retention by age only (D318) |
| `hops`, `max_hops` | Forwards so far, and the origin's bound: forward only while `hops < max_hops` (D316) |
| `body: P2pBody` | `IncidentSummary`, `ResourceOffer` or `AssignmentUpdate`; Parts I and J extend their variants (D317) |

Every peer message and the largest `discover` answer fit one 1,400-byte datagram with tarpc's wrapping
(`proto::tests::the_largest_peer_update_and_discover_answer_fit_one_datagram`).

**The presence agent** (`src/presence.rs`, from `part-h-presence`, D326–D335). The client side of the calls above.

| Item | What it is |
|------|------------|
| `MeshClient::join(user, role, zone, capabilities)` | Registers the user, advertising this program's peer endpoint, and keeps renewing its lease until `leave`; returns the lease (D326, D331, D336) |
| `leave(user)`, `move_zone(user, zone)` | Stop and deregister; register again with the new zone |
| `discover(query)`, `discover_zone(z)`, `discover_capability(c)` | Ask every node; a limit above 16 is lowered (D321, D331) |
| Sending | Every node, the report's retry waits and budget; ends at once with `Rejected` when every node refuses (D327) |
| Renewal | One loop per program; each user at a third of its lease ±10%; a failed renewal tries again after at most 2 s (D328, D329) |
| Lost lease | `Unknown`, or no renewal that worked for a whole lease: register again, same incarnation (D329) |
| Offline | Nothing is sent; on `go_online` every joined user registers again (D329) |
| Events | `presence_registered`, `presence_renewed`, `presence_lost`, `presence_left`, `discovered` (D334) |

**The P2P link** (`src/p2p.rs`, from `part-h-p2p`, D336–D339, D460–D465).

| Item | What it is |
|------|------------|
| Endpoint | Opened in `MeshClient::new` on the first free UDP port of `[p2p] port_min..port_max` (default 20000–20999; `port_min = 0`: any port), advertised as the local IP toward the first node plus that port (D336, D337). `peer_addr()` returns it |
| `new_update(from, to, zone, version, max_hops, body)` | A new envelope with a fresh `UpdateId` (counter from the current time), `hops` 0 and `created_at_ms` now (D339) |
| `send_peer(peer_addr, envelope)` | Up to `[p2p] tries` (3) of `try_ms` (500 ms) each, same update ID; returns `Delivered { ack, latency, tries }` or `PeerError` (D339) |
| `take_peer_updates()` | Through zone gossip since `part-i-gossip` (D360). The inbox, once: updates for a user of this program (`to.client` is its ID) or for a zone; others are `Refused("not here")`. 1,024 waiting at most, then `Refused("busy")` (D460, D462) |
| Duplicates | Update IDs seen in the last 300 s, at most 10,000, answer `Duplicate` and are not handed on twice (D461) |
| Stubs | One per peer address, at most 256, least recently used dropped first (D463) |
| Offline | The endpoint and every stub sit behind the program's offline gate: nothing sent, everything arriving dropped (D338) |
| Events | `p2p_listening { addr }`, `p2p_sent { update, to_addr, ack, tries, latency_us }`, `p2p_received { update, from, hops, outcome }` (D464) |
| Config | `[p2p] port_min`, `port_max`, `try_ms`, `tries` |

## Zone gossip (Phase 2, Part I, D340–D369, D490)

The pure core and the agent in `src/gossip.rs`. No new message: zone updates are `P2pEnvelope`s with `to: None`, sent with
`deliver` like any peer update. `take_peer_updates()` now hands over what gossip found new (D360), not the raw inbox.

| Item | What it is |
|------|------------|
| Who publishes | The reporting program, as origin, when its report's answer is committed, Expired included; never a provisional one (D351, D356, D366) |
| What | `IncidentSummary` at `version` 1, and `AssignmentUpdate` at `version` = the commit's `log_index` (D355); `max_hops` = `[gossip] hop_cap` |
| Forwarding | A program with a joined user in the zone forwards a new zone update to `fanout` programs of the zone while `hops < min(max_hops, hop_cap)`, never to itself or the origin (D345–D348, D354, D359) |
| Dropped | A seen update ID (the endpoint answers `Duplicate`, D461); a version at most the subject's highest (`obsolete`); a zone this program has no user in (`not_subscribed`). The last two are acked `Accepted` by the endpoint and counted at the receiver (D342, D348, D353) |
| Zone list | `discover` for the zone, one address per program, at most 16 records (D321), one per program before any program's second (D288); asked for on first use (waiting at most `refresh_ms`), then again in the background once older than `refresh_ms`. A failed answer keeps the old list (D357, D358) |
| Sends | `send_peer` (3 × 500 ms), concurrent, at most `max_in_flight`; past it the gossip task waits (D362, D363). A copy that gets no ack, finds the program offline, or is answered `busy` is held by Part K's store-and-forward and sent again (D415) |
| Subjects | Versions count per summary (incident), assignment (incident) or offer (`ResourceId`, D490) (D343) |
| Events | `gossip_published { update, zone, kind, version, targets }`, `gossip_received { update, zone, kind, hops, outcome, forwarded, age_ms }`, `gossip_send_failed { update, to_addr, reason }`, `gossip_zone_refreshed { zone, programs, ok, latency_us }` (D365). `age_ms` compares the origin's clock with the receiver's |
| Config | `[gossip] fanout` (3), `hop_cap` (7), `seen_cap` (10000), `seen_max_age_ms` (300000), `refresh_ms` (10000), `max_in_flight` (256); all optional (D364) |

## Resource offers and claims (Phase 2, Part J, D370–D381)

A third state machine on the shared log, beside the presence directory, in `src/claims.rs`; its four commands are in the Raft
log table above (D370, D371). No new config section: a claim's lease is its offer's own `available_until_ms`, judged against
the presence directory's own log clock (`Directory::clock_ms`), not a second tick (D371, D379).

**How a node answers (`node/claims.rs`).** As the presence directory: a node that is not serving stays quiet. A write is
proposed by one node only, the member of its view at `sample_mix(sample_mix(resource.provider) ^ resource.seq) mod size`;
the others stay quiet (D376). The proposer commits, then replies from the outcome, trimmed to what a caller needs:
`Offered`/`Claimed`/`Reconciling`/`Released`/`Resolved` carry their `log_index` (and `token` where one exists); `Refused`,
`StaleRelease` and `NotOwner` become `Refused(reason)`; `Unknown` becomes `Rejected(reason)` (D371, D375, D378). Node events:
`resource_offered { resource, provider, capability, zone, capacity, available_until_ms, log_index, latency_us }` for each
`offer_resource` committed; `claim_write { resource, claimant, quantity, kind, outcome, speculative, log_index, latency_us }`
for each `claim_resource` or `release_claim` committed, `kind` being `claim` or `release`; `claim_conflict { resource,
claimant, kind, log_index }` alongside a `Refused` (`kind: online_refused`) or `Reconciling` (`kind:
reconciliation_opened`) outcome; `reconciliation_resolved { resource, challenger, winner, by, wait_ms, log_index }` for each
`resolve_reconciliation` committed (`by: owner`) and for each entry a release granted (`by: release`, D382), `wait_ms` from the challenger's own clock when it first tried to the resolving node's
clock. Once a second each node logs `claims_state { last_applied, digest, offers, reconciling, claimed, refused, resolved,
auto_granted }`, `digest` being the claims' own (D380). Beside it, from the same loop, `phase2_rows { last_applied, volunteers, volunteers_live,
volunteers_held, offer_units, offer_units_live, offer_units_held }`: Part I's rows of the responder table for online volunteers
and offer units (D497). The executor logs `phase2_assigned { request, responder, kind, source }` when its committed result sends
one, `kind` being `volunteer` or `offer` and `source` the user (`client/user`) or the resource (`provider/seq`). A claim counts
the planner's held units of the offer against its capacity, as it counts other claimants' units (D494).

**Claims calls**, four new `ClientRpc` methods sent to every node like `submit` and the presence calls. They are client
traffic too: a silenced node drops them (D324, D375).

| Method | Reply | What it is |
|--------|-------|------------|
| `offer_resource(ResourceOffer)` | `ClaimReply` | Record the offer, or replace this provider's own offer at the same ID (D371) |
| `claim_resource(resource, claimant, quantity, speculative, at_ms)` | `ClaimReply` | Claim `quantity` units, up to capacity; `speculative` marks a claim first made offline (D376, D377) |
| `release_claim(resource, claimant, token)` | `ClaimReply` | Give up the claim held under `token` (D375) |
| `resolve_reconciliation(resource, resolver, token, winner)` | `ClaimReply` | Settle the entry, as the offer's owner (D378) |

| Type | Fields |
|------|--------|
| `ResourceId` | `provider: ClientId`, `seq: u64`, minted by the offering client, no coordination needed (D372) |
| `ResourceOffer` | `id`, `provider`, `capability`, `zone`, `location`, `capacity`, `available_until_ms` (D371, D374, D379) |
| `ReconciliationWinner` | `Challenger` (evicts enough incumbents, most recently accepted first) or `Incumbents` (closes the entry, changing nothing) (D378) |
| `ClaimReply` | `Offered { log_index }`, `Claimed { token, log_index }`, `Reconciling { token, log_index }`, `Released { log_index }`, `Resolved { log_index }`, `Refused(reason)`, `Rejected(reason)` |

**The client side** (`src/client.rs`, `MeshClient`). `offer_resource`, `claim_resource`, `release_claim` and
`resolve_reconciliation` each fire once to every node and take the first real answer; exactly one node ever answers, so this
is one round, not `submit`'s retry budget (D376). `claim_resource` fails at once with `Offline` while the client is offline;
`claim_resource_or_queue` instead keeps the claim, offline or when an online try gets no answer, in the claims outbox,
`<metrics.dir>/claims-client-<id>.jsonl`, an `Outbox<QueuedClaim>` on disk beside the reports' outbox;
`MeshClient::pending_claims` counts it. On `go_online`, right after the reports' outbox flush, `flush_pending_claims` resends the
queued claims with `speculative: true`, one at a time in the order they were made; a claim leaves the outbox once it has an
answer, and one with none stays for the next reconnect (D377, D414).

Demo scenario 8 (`tests/claims.rs`): an online claimant takes a one-capacity resource; a second claimant goes offline,
queues its claim, and reconnects, surfacing a reconciliation entry instead of a silent refusal; the resource's owner
resolves it for the challenger.

## The Phase 2 workload (Part L, D430–D442)

No message changes. `loadgen` reads `[workload]` from the config; nodes ignore it.

| Key | Default | What it does |
|-----|---------|--------------|
| `workload.lifecycle` | false | true: each user registers, subscribes to its home zone, then does one action per think time as its role says: report, discover, send to a peer, offer, claim or move zone. Needs the closed loop and `--think-ms` above 0 (D430) |
| `workload.ordinary_percent`, `responder_percent`, `provider_percent` | 80, 15, 5 | Users per role; they must add up to 100. Fixed by position, so 100 users are exactly 80, 15 and 5 (D431) |
| `workload.offline_chance_per_min_percent` | 0 | Each whole minute, the chance a program goes offline through Part K's switch (D432). Not with `--offline-at-s` |
| `workload.offline_for_ms` | 20000 | How long each outage lasts; under 60000, so it ends inside its minute |
| `workload.claim_delay_ms` | 0 | A responder's wait between picking an offer and claiming it, so it claims on older news: the conflict sweep's injected delay. Under 60000 (D442) |

| Event | When |
|-------|------|
| `workload_started` | At the start: users per role, the outage settings and `claim_delay_ms` |
| `workload_done` | At the end: `actions`, keyed `action:outcome`, and `outages` (D433, D441) |

Outcomes (D436, D441): presence calls `ok`, `rejected` (a node refused, D325), `gave_up`, `offline`, `not_joined`, `no_endpoint`; peer sends `delivered`, `duplicate`, `refused`, `held`, `offline`, `gave_up`, `failed`, `no_peer`, `nothing_to_send`; `subscribe:with_join` (D359); offers `offered` (a new resource), `renewed`; claims `claimed`, `refused` (an online conflict), `reconciling`, `queued` (in Part J's claims outbox), `not_queued`, `no_offer`; releases `released`, `nothing_held`; any claims call also `rejected`, `offline`, `timeout`. Updates other programs delivered count as `peer_received:<kind>`.

A provider keeps one resource on offer: 1 to 3 units, 60 s, renewed in place and replaced by a new ID once half its time is left; a renewal keeps the end time, so no claim outlives it. A responder claims one unit of an offer its program heard of (its own providers', or a peer's `ResourceOffer` update), and gives it back the next time it would claim (D441).
