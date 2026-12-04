# Phase 2 results (full profile, build 450e6a9)

From `analysis/phase2_stream.py` over the final series on client PC 1, 2026-11-29: 5 runs per cell, 30 s warm-up and 120 s measured, mean ± 95% interval (Student t). The build is `lab-final` (`450e6a9`): main `8c7b87b` with D382 (a release settles waiting conflicts) and D452 (the server-failure cell). Client PCs 2 and 3 wired, nodes 1 and 3 on the lab Wi-Fi. Counts of mismatches are totals over the runs. The LaTeX tables in `docs/report/phase2/sections/09-results.tex` are typed from these.

## Scenario 5: discovery and presence

| Users per PC | Discovery client p50 ms | client p99 ms | node p50 ms | Register p50 ms | Converged p50 ms | Converged p99 ms | Directory mismatches |
|---|---|---|---|---|---|---|---|
| 100 | 42.2 ± 0.0 | 53.9 ± 0.6 | 0.01 | 23.1 ± 0.4 | 26.5 ± 0.5 | 104.2 ± 10.1 | 0 |
| 1,000 | 32.5 ± 0.1 | 53.7 ± 0.4 | 0.04 ± 0.00 | 32.7 ± 0.2 | 38.3 ± 0.5 | 161.5 ± 6.3 | 0 |
| 5,000 | 29.5 ± 0.1 | 54.3 ± 0.7 | 0.22 ± 0.00 | 41.2 ± 0.9 | 49.0 ± 1.1 | 203.0 ± 17.5 | 0 |

## Scenario 5 under a server failure (1,000 users per PC)

| Run | Reports answered/s | Gave up | Report p99 ms | Discovery client p50 ms | client p99 ms | Converged p99 ms | Directory mismatches |
|---|---|---|---|---|---|---|---|
| No fault | 1,333 ± 2 | 0.0 | 210 ± 5 | 32.5 ± 0.1 | 53.7 ± 0.4 | 161.5 ± 6.3 | 0 |
| Node silenced 20 s | 1,332 ± 4 | 0.0 | 218 ± 11 | 32.6 ± 0.1 | 54.1 ± 2.5 | 183.4 ± 25.7 | 0 |

## Scenario 6: P2P link and zone gossip

| Users per PC | Round trip p50 ms | Round trip p99 ms | Acknowledged | Coverage | Duplicates per delivery | Sends per update | Hops, mean |
|---|---|---|---|---|---|---|---|
| 100 | 42.2 ± 0.0 | 54.5 ± 0.8 | 100.0 ± 0.0% | 50.8 ± 0.2% | 2.12 ± 0.00 | 47.13 ± 0.19 | 1.48 ± 0.01 |
| 1,000 | 37.5 ± 0.0 | 56.2 ± 0.4 | 99.9 ± 0.1% | 47.7 ± 0.2% | 1.74 ± 0.00 | 44.59 ± 0.17 | 1.95 ± 0.01 |
| 5,000 | 38.8 ± 0.1 | 59.5 ± 0.6 | 100.0 ± 0.0% | 19.0 ± 0.3% | 1.07 ± 0.01 | 19.54 ± 0.22 | 1.85 ± 0.01 |

## Scenario 6: the cloud against P2P

| Users per PC | Reports answered/s | P2P sends/s | Cloud client port KB/s | Cloud bytes per report | Cloud over clients' cloud sockets |
|---|---|---|---|---|---|
| 100 | 134 ± 1 | 12,712 ± 158 | 162 ± 3 | 1,209 | 1.000 ± 0.000 |
| 1,000 | 1,333 ± 2 | 117,564 ± 362 | 947 ± 7 | 710 | 1.000 ± 0.000 |
| 5,000 | 3,149 ± 31 | 120,644 ± 478 | 2,302 ± 50 | 731 | 1.000 ± 0.000 |

## Scenario 7: reports made offline

| Outage chance/min | Offline share | Outages | Reports queued | Answered on return | Expired | Reconciliation p50 ms | p99 ms |
|---|---|---|---|---|---|---|---|
| 0% | 0% | 0.0 | 0 | 0 | 0 | -- | -- |
| 10% | 2.9% | 5.2 ± 3.3 | 4,709 ± 3,171 | 4,975 ± 3,166 | 0 | 11,778 ± 988 | 35,175 ± 25,099 |
| 30% | 8.9% | 16.0 ± 5.8 | 14,010 ± 5,093 | 15,640 ± 5,125 | 0 | 25,971 ± 22,769 | 84,732 ± 31,779 |

The reconciliation delay is the reports' resend, 16 at a time (`reconcile_reports_p50_ms` 5.9 to 6.6 s in all 10 runs),
then the claims', one at a time. The claims' part had a median of 39 s in runs 1 and 5 at 30% (a claim with no answer
holds the rest for its call budget, about 36 s; 4 to 14 claims a run at 30% got none), which gives that row its wide
interval; the other runs measured 12 to 13 s.

The page in the end-to-end session was offline 10 s: 29 programs held 1,033 updates for it, all delivered after its
return, the first 0.36 s after, the median 2.04 s, the last 5.36 s.

Queued and answered are counted in the measured time, so a report queued in the warm-up and answered after it is in the
answered column only. Over whole runs (every client log, 2026-12-03) the two are equal in each of the 10 runs with outages:
29,557 queued and answered at 10%, 86,803 at 30%.

## Scenario 7: held updates and offline claims

| Outage chance/min | Updates held | Delivered later | Dropped too old | limit | obsolete | refused | Claims queued | Reconciling on return |
|---|---|---|---|---|---|---|---|---|
| 0% | 2,172,585 ± 11,587 | 95,978 ± 4,978 | 0 | 2,115,081 ± 11,172 | 51 ± 10 | 0 | 304.0 ± 84.4 | 0.0 |
| 10% | 2,337,786 ± 99,592 | 75,059 ± 16,379 | 0 | 2,294,484 ± 102,122 | 113 ± 37 | 0 | 585.4 ± 209.5 | 182.0 ± 145.8 |
| 30% | 2,382,454 ± 80,932 | 65,748 ± 9,391 | 0 | 2,342,495 ± 86,992 | 201 ± 31 | 0 | 1,288.8 ± 334.3 | 477.6 ± 182.0 |

Updates are held for a peer that answers busy or whose tries all fail, not only for one that is offline, so there are holds
with no outages: the zone's copies over each program's 256 in flight. The outcomes can exceed the holds: an update held in the
warm-up is counted only when let go, and one pushed out over the limit while a redelivery round was already sending it is
counted as dropped and as delivered (2,436 such updates in one program's log of the 0% cell, run 1).

## Scenario 8: claims and conflicts

| Claim delay ms | Claims/s | Granted | Refused online per 1,000 | Reconciling per 1,000 | Claim p50 ms | p99 ms | Claims mismatches |
|---|---|---|---|---|---|---|---|
| 0 | 77.7 | 5,646 ± 528 | 394.0 | 0.0 | 32.8 ± 0.7 | 142.5 ± 10.3 | 0 |
| 500 | 73.2 | 5,642 ± 653 | 348.6 | 0.0 | 32.8 ± 0.5 | 139.0 ± 12.0 | 0 |
| 2,000 | 61.0 | 4,902 ± 305 | 299.1 | 0.0 | 32.6 ± 0.9 | 139.8 ± 10.2 | 0 |

The refusals fall as the delay grows because the delay lowers the pressure on the units, not because the news is newer: a
responder's news has no fill level, so its age shows only as claims on offers already ended, answered unknown, 2.8, 79.0 and
229.2 a run. Claims a run fell from 9,321.6 to 8,782.8 and 7,321.0, refusals from 3,672.8 to 3,061.4 and 2,189.8, while
providers made about 520 offers a run in each cell.

## Scenario 8: who settled each conflict

Whole runs, replayed in log order from every node's `claim_conflict` (reconciliation_opened) and `reconciliation_resolved`,
deduplicated by log index; open at the end from the last `claims_state`. A claimant holds one entry per offer, so its later
claim on the same offer replaces the entry. Settled and open add up to the entries, but for 0.2 and 2.2 a run whose opening
the proposer did not log. In the measured time only, the analysis counts 171.6 and 457.6 claims sent to reconciliation.

| Cell | Claims sent to reconciliation | Replacing the claimant's own entry | Entries | Settled by a release | Resolved by the owner | Open at the end |
|---|---|---|---|---|---|---|
| Outages 10% | 180.4 ± 142.4 | 63.8 ± 97.6 | 116.6 ± 54.1 | 27.6 ± 12.5 | 0.0 | 89.2 ± 51.5 |
| Outages 30% | 475.2 ± 173.7 | 160.2 ± 128.5 | 315.0 ± 94.1 | 75.6 ± 29.8 | 0.0 | 241.6 ± 72.4 |
| Delay 0 ms | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| Delay 500 ms | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| Delay 2,000 ms | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |

## Scenario 9: throughput and latency

| Users per PC | Users in all | Reports answered/s | Gave up | Mean ms | p50 ms | p95 ms | p99 ms | Phase 2 actions/s |
|---|---|---|---|---|---|---|---|---|
| 100 | 300 | 134 ± 1 | 0.0 | 94 ± 1 | 91 ± 1 | 124 ± 3 | 166 ± 9 | 279 ± 1 |
| 1,000 | 3,000 | 1,333 ± 2 | 0.0 | 102 ± 0 | 95 ± 1 | 152 ± 4 | 210 ± 5 | 2,651 ± 28 |
| 5,000 | 15,000 | 3,149 ± 31 | 379.4 ± 40.1 | 2,050 ± 23 | 1,739 ± 1 | 7,395 ± 97 | 14,928 ± 440 | 7,193 ± 272 |

## Scenario 9: resources

| Users per PC | Node cores | Node queue mean | Node memory MB | Node network MB/s | Node queue highest | Client PC CPU busy p95 | Client PC memory free lowest MB |
|---|---|---|---|---|---|---|---|
| 100 | 0.3 ± 0.0 | 0 | 35 ± 0 | 0.3 ± 0.0 | 0 | 0.05 ± 0.01 | 11,959 ± 92 |
| 1,000 | 1.8 ± 0.0 | 1 ± 0 | 193 ± 0 | 0.6 ± 0.0 | 17 ± 9 | 0.26 ± 0.01 | 11,856 ± 194 |
| 5,000 | 4.6 ± 0.4 | 49 ± 4 | 488 ± 8 | 1.3 ± 0.1 | 64 ± 1 | 0.30 ± 0.01 | 11,514 ± 101 |


## Scenario 9: the stress sweeps (D455)

Four sweeps on main `3fa4013` (the final series' node and load programs; only the page differs), 2026-12-01, full profile: `ph2stress` (the cells' 4 planner threads, 3 runs a step), `ph2pool` (Phase 1's 20 threads), `ph2tuned` (all of Phase 1's stress settings: 20 threads, 60,000 responders, a silent node dropped after 1 s) and `ph2light` (the same, no planning work); the last three 1 run a step. **Operations** are every request the cloud answered a second (`analysis/phase2_ops.py`, within 0.3% of `analyze.operations_metrics` on a run both read). Reports, pace, resends and latency come from the programs' summaries (`analysis/phase2_stress_check.py`): the p50 is the median program's, the p99 the slowest program's. Node cores from `phase2_stream.py` where the run fitted one PC. "Holds" is the strict rule (no give-up, every program's p99 under 1 s, at least 95% of the users' pace); "peak only" drops the pace condition.

| Sweep | Users per PC | Runs | Operations/s | Reports/s | Pace | Resent | p50 ms | p99 ms | Gave up | Node cores | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Cells' pool, 4 threads | 1,500 | 3 | 4,720 ± 280 | 1,991 ± 9 | 100 ± 0% | 0.05 ± 0.07% | 95 | 289 | 0 | 2.7 ± 0.3 | Holds |
| Cells' pool, 4 threads | 1,750 | 3 | 5,534 ± 254 | 2,310 ± 25 | 99 ± 1% | 0.15 ± 0.27% | 97 | 354 | 0 | 2.9 ± 0.2 | Holds |
| Cells' pool, 4 threads | 1,750, 5 min | 1 | 5,392 | 2,315 | 99% | 0.15% | 98 | 254 | 0 | 3.4 | Holds |
| Cells' pool, 4 threads | 1,850 | 3 | 5,906 ± 260 | 2,437 ± 42 | 99 ± 2% | 0.25 ± 0.31% | 99 | 1,700 | 0 | 3.0 ± 0.1 | falls |
| Cells' pool, 4 threads | 2,000 | 3 | 6,343 ± 91 | 2,610 ± 14 | 98 ± 1% | 0.41 ± 0.17% | 105 | 1,735 | 0 | 3.3 ± 0.1 | falls |
| Cells' pool, 4 threads | 2,500 | 3 | 7,187 ± 903 | 2,873 ± 155 | 86 ± 5% | 5.20 ± 2.55% | 136 | 3,662 | 0 | 4.1 ± 1.4 | falls |
| Phase 1's pool, 20 threads | 3,000 | 1 | 8,925 | 3,803 | 95% | 0.01% | 115 | 331 | 0 | 8.4 | Holds |
| Phase 1's pool, 20 threads | 4,000 | 1 | 12,566 | 5,230 | 98% | 0.03% | 120 | 276 | 0 | 10.5 | Holds |
| Phase 1's pool, 20 threads | 4,000, 5 min | 1 | 10,651 | 4,956 | 93% | 0.01% | 139 | 706 | 0 | 12.6 | peak only |
| Phase 1's pool, 20 threads | 4,500 | 3 | 13,961 ± 500 | 5,851 ± 16 | 98 ± 0% | 0.09 ± 0.06% | 125 | 306 | 0 | 12.0 ± 0.9 | Holds |
| Phase 1's pool, 20 threads | 4,500, 5 min | 1 | 12,708 | 5,680 | 95% | 0.05% | 143 | 616 | 0 | -- | peak only |
| Phase 1's pool, 20 threads | 5,000 | 3 | 14,932 ± 723 | 6,220 ± 214 | 93 ± 3% | 0.08 ± 0.02% | 166 | 1,221 | 0 | 13.6 ± 0.4 | falls |
| Phase 1's pool, 20 threads | 7,000 | 1 | 14,681 | 5,149 | 55% | 8.14% | 1,264 | 3,741 | 0 | 11.1 | falls |
| Phase 1's stress settings | 5,000 | 1 | 15,171 | 6,386 | 96% | 0.01% | 168 | 384 | 0 | 11.6 | Holds |
| Phase 1's stress settings | 6,000 | 1 | 18,058 | 7,581 | 95% | 0.01% | 185 | 423 | 0 | 13.6 | peak only |
| Phase 1's stress settings | 6,500 | 1 | 19,554 | 8,204 | 95% | 0.00% | 189 | 397 | 0 | 14.6 | peak only |
| Phase 1's stress settings | 7,000 | 1 | 21,581 | 8,810 | 94% | 0.02% | 194 | 408 | 0 | 12.2 | peak only |
| Phase 1's stress settings | 7,000, 5 min | 1 | 15,538 | 6,591 | 71% | 5.17% | 181 | 24,285 | 3,579 | -- | falls |
| Phase 1's stress settings | 8,500 | 1 | 25,825 | 10,278 | 91% | 0.07% | 246 | 755 | 0 | 15.0 | peak only |
| Phase 1's stress settings | 9,000 | 1 | 26,165 | 10,619 | 89% | 0.04% | 298 | 867 | 0 | 18.2 | peak only |
| Phase 1's stress settings | 10,500 on 2 PCs, 5 min | 1 | 21,294 | 8,919 | 96% | 0.01% | 181 | 362 | 0 | -- | Holds |
| Phase 1's stress settings | 11,000 | 1 | 26,879 | 9,415 | 64% | 0.21% | 1,109 | 1,445 | 0 | 15.3 | falls |
| Phase 1's stress settings | 13,000 | 1 | 29,600 | 9,135 | 53% | 11.25% | 1,471 | 7,277 | 4 | -- | falls |
| The same, no planning work | 6,000 | 1 | 18,317 | 7,729 | 97% | 0.01% | 152 | 359 | 0 | -- | Holds |
| The same, no planning work | 8,000 | 1 | 25,165 | 10,124 | 95% | 0.08% | 178 | 457 | 0 | 4.0 | peak only |
| The same, no planning work | 8,500 | 1 | 1,053 | 584 | 5% | 78.97% | 12,097 | 31,020 | 32,475 | 8.1 | falls |
| The same, no planning work | 9,000 | 1 | 3,062 | 2,017 | 17% | 23.62% | 45 | 29,467 | 22,349 | 8.4 | falls |
| The same, no planning work | 10,000 | 1 | 1,312 | 600 | 5% | 57.48% | 7,294 | 30,316 | 61,784 | 7.8 | falls |
| The same, no planning work | 12,000 | 1 | 1,077 | 428 | 3% | 88.33% | 14,756 | 30,294 | 67,211 | 8.1 | falls |

- **Peak:** Phase 1's stress settings at 9,000 users per PC, 26,165 operations a second (10,619 reports), p99 867 ms, none given up.
- **Five minutes above 20,000:** 21,000 users on client PCs 1 and 3 (10,500 each, `experiments/hosts-ph2-two`): 21,294 operations a second (8,919 reports), 95.6% of the users' pace, p99 362 ms, none given up, no node dropped, one digest at the end. The same users on three client PCs (`ph2tuned-hold7000`) lost client PC 2 to its slowed Wi-Fi path: 3,579 gave up there, client PCs 1 and 3 ran at full rate.
- **No planning work:** holds 8,000 users per PC, 25,165 operations a second; collapses from 8,500 (node links break, every node degraded).
- **Every report accounted for:** 61 stress and extra runs, 40,387,304 reports, 0 unaccounted, 202,694 gave up (past an edge or on client PC 2's path). The state's checkpoints never differed (48,872 compared); the directory and claims differed twice each, in `ph2light-12000` only, within node 2's own copy before it started again from the log.

### The rule and Phase 1, corrected (2026-12-03, D530)

"Peak only" above was first labelled "holds by Phase 1's rule". Phase 1's rule was not that: a rate held there if at
least 99% of the offered rate was answered, nobody gave up and the p99 stayed under 3 s, in 5 runs of 5 (open loop).
The strict rule here (pace at least 95%) is the one of Phase 1's kind; the looser one is now called the peak rule.
Exact paces from `analysis/phase2_stress_check.py`: Phase 1's settings 5,000: 95.8%, 6,000: 94.8%, 6,500: 94.7%,
7,000: 94.5%, 8,500: 90.7%, 9,000: 88.5%, 10,500 on 2 PCs: 95.6%; no planning 6,000: 96.7%, 8,000: 94.96%; Phase 1's
pool 3,000: 95.1%, 4,000 5 min: 93.0%, 4,500 5 min: 94.7%.

- **Like for like with Phase 1:** Phase 1's settings hold 5,000 users per PC by the strict rule: 15,171 operations a
  second, 6,386 reports (Phase 1: 12,000 reports with planning). No planning: 6,000 users per PC, 18,317 operations,
  7,729 reports (Phase 1: 30,000). About half Phase 1's reports, a quarter more than its operations with planning.
- **Peak:** 26,165 operations a second at 9,000 users per PC, 88.5% of the pace: the most answered with every report
  answered, not a rate held.
- **Refusals in the cells' pool sweep:** plans refused a run, 1,500: 47 to 1,313; 1,750: 1,134 to 4,635; 1,850: 3,297
  to 7,544; 2,000: 10,225 to 14,227; 2,500: 105,609 to 148,690. Phase 1's pool at 3,000: 61,933, all on node 2.

### What ran out at each edge (2026-12-03, from the stress runs' cached figures)

| Sweep | Users/PC | Runs | Node cores | Planner queue, highest | Node UDP drops | Lost at first send | Node network MB/s |
|---|---|---|---|---|---|---|---|
| Cells' pool | 1,750 | 3 | 2.9 ± 0.2 | 61 ± 2 | 0 | 0% | 0.85 ± 0.01 |
| | 1,850 | 3 | 3.0 ± 0.1 | 63 ± 1 | 0 | 0% | 0.88 ± 0.01 |
| Phase 1's pool | 4,500 | 3 | 12.0 ± 0.9 | 248 ± 156 | 0 | 0% | 1.64 ± 0.08 |
| | 5,000 | 3 | 13.6 ± 0.4 | 2,010 ± 1,258 | 0 | 0% | 1.76 ± 0.03 |
| Phase 1's settings | 9,000 | 1 | 18.2 | 2,634 | 0 | 0% | 2.84 |
| | 11,000 | 1 | 15.3 | 3,865 | 0 | 0% | 2.36 |
| No planning | 8,000 | 1 | 4.0 | 1 | 0 | 0% | 2.27 |
| | 8,500 | 1 | 8.1 | 4,116 | 327,025 | 55% | 0.82 |

No client PC dropped a datagram at its sockets in any step (`udp_drops_client_pc_max` 0). At 8,500 with no planning the
nodes entered degraded mode 18 times.

### Network on every PC (2026-12-03)

Four runs, one each, with `/proc/net/dev` read once a second on all six PCs (`runs/ph2bw/*/run-1/bw-*.log`). MB/s in and
out together over the 2 measured minutes, busiest second in brackets.

| Run | Client PC 1 | Client PC 2 | Client PC 3 | Node 1 | Node 2 | Node 3 |
|---|---|---|---|---|---|---|
| 1,000 users/PC | 2.8 (4.1) | 2.7 (4.0) | 0.8 (0.8) | 0.6 (0.7) | 0.7 (0.8) | 0.7 (0.8) |
| 5,000 users/PC | 3.1 (4.1) | 2.4 (3.9) | 1.7 (2.0) | 1.3 (1.5) | 1.4 (1.6) | 1.4 (1.6) |
| Phase 1's settings, 9,000 | 4.0 (4.5) | 2.1 (2.7) | 3.5 (3.9) | 2.3 (2.6) | 2.4 (2.7) | 2.4 (2.5) |
| No planning, 8,500 | 0.6 (1.4) | 0.5 (1.4) | 0.5 (1.4) | 0.5 (1.8) | 0.8 (4.4) | 0.5 (2.5) |

Links: client PC 1, client PC 3 and node 2 on 1 Gbit/s cable; client PC 2 (its route to the nodes) and nodes 1 and 3 on
the Wi-Fi at 540 Mbit/s. The busiest PC used about 3% of its link.

## Scenarios 1 to 4 with Phase 2 on (D456)

| Users per PC | Runs | Operations/s | Detected ms | p99 before ms | p99 during ms | p99 after ms | Recovery ms | Rejoins confirmed | Gave up | Mismatches |
|---|---|---|---|---|---|---|---|---|---|---|
| 100 | 5 | 309 ± 2 | 179 ± 10 | 158 ± 12 | 129 ± 36 | 155 ± 9 | 80 ± 5 | 5 of 5 | 0 | 0 |
| 1,000 | 5 | 3,173 ± 57 | 176 ± 1 | 232 ± 30 | 153 ± 11 | 219 ± 10 | 658 ± 55 | 5 of 5 | 0 | 0 |
| 1,750 | 5 | 5,264 ± 357 | 176 ± 5 | 279 (runs 1-3) | 1,222 (runs 1-3) | 248 (runs 1-3) | 1,249 ± 285 | 5 of 5 | 0 | 0 |
| 1,000, elected faults (34) | 3 | 2,907 ± 34 | 174 ± 4 | -- | -- | -- | 329 ± 98 | 32 of 33 | 0 | 0 |

| Users per PC | Runs | Bid rounds/s | Window ms | Node 1 % | Node 2 % | Node 3 % | Fairness | Bid msgs/report | All msgs/report |
|---|---|---|---|---|---|---|---|---|---|
| 100 | 5 | 134 | 20.9 | 4.3 ± 0.4 | 50.4 ± 0.7 | 45.3 ± 0.7 | 0.72 | 2.39 | 9.17 |
| 1,000 | 5 | 1,335 | 20.9 | 12.4 ± 0.5 | 49.2 ± 0.4 | 38.4 ± 0.4 | 0.82 | 0.35 | 2.14 |
| 5,000 | 5 | -- | -- | 32.6 ± 1.0 | 35.6 ± 0.8 | 31.8 ± 0.5 | 1.00 | 0.16 | 1.55 |
| 4,500, Phase 1's pool | 3 | -- | -- | 26.6 ± 0.9 | 47.8 ± 1.6 | 25.6 ± 2.5 | 0.91 | 0.08 | 1.62 |
| 9,000, Phase 1's settings | 1 | -- | -- | 34.1 | 32.7 | 33.2 | 1.00 | 0.04 | 1.15 |
| 1,000, node 1 slowed 5x | 5 | 1,284 | 20.9 | 4.7 ± 0.4 | 50.7 ± 8.2 | 44.6 ± 8.2 | 0.72 | 0.38 | 2.43 |

Client PC 2's slowed path from about 18:00 fell on `ph2fault-1750` runs 4 and 5, `ph2skew-1000` and `ph2random-1000`: its programs answered 8 to 22% fewer reports and resent more; the cloud's figures above did not change with it.

### Failure at stress load (2026-12-03)

`ph2tuned-6000` with `victim=leader silence_ms=20000` (node 1 silenced for 20 s a third of the way in), 3 runs,
`runs/ph2tfault/6000/run-1..3`; the cell file was not kept in `experiments/`.

| Run | Operations/s | Detected, ms (mean of all suspicions) | Recovery, ms | p99 before / during / after, client PCs 1 and 3, ms | Reports/s before / during / after, PCs 1 and 3 | Gave up (client PC 2) | Checkpoints compared, mismatches |
|---|---|---|---|---|---|---|---|
| 1 | 13,802 | 1,030 | 4,078 | 432 / 919 / 374 | 5,034 / 5,092 / 5,019 | 542 | 897, 0 |
| 2 | 14,062 | 1,045 | 4,062 | 364 / 1,000 / 429 | 5,066 / 5,097 / 5,007 | 291 | 914, 0 |
| 3 | 14,139 | 1,018 | 3,971 | 394 / 919 / 570 | 5,054 / 5,125 / 5,015 | 405 | 922, 0 |

Mean 14,001 ± 437 operations/s, detection 1,031 ± 34 ms, recovery 4,037 ± 143 ms. Client PCs 1 and 3 gave up 0. Node 1's
digest matched at all 450 shared checkpoints after its rejoin in run 1. Directory and claims digests: 0 mismatches.

### Interrupted requests and every fault (2026-12-03, D529, `analysis/phase2_failover.py`)

Interrupted: the silenced node won the bid round in the 5 s before `silenced`, and no node had replied by then. Followed
to `client_done` / `client_gave_up` by request ID.

| Users per PC, fault | Runs | Faults | Elected | Interrupted | Answered by the others | By the silent node | Its plan carried | Planned again | Resent | Gave up | Replayed | Work before current |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 100, node 1 silenced 20 s | 5 | 5 | 0 | 2 | 2 | 0 | 0 | 2 | 0 | 0 | 3,924 to 4,028 | 0 |
| 1,000, node 1 silenced 20 s | 5 | 5 | 0 | 65 | 65 | 0 | 36 | 29 | 24 | 0 | 7,853 to 8,128 | 0 |
| 1,750, node 1 silenced 20 s | 5 | 5 | 0 | 337 | 337 | 0 | 164 | 173 | 99 | 0 | 6,691 to 8,185 | 0 |
| 1,000, elected faults | 3 | 34 | 34 | 1,329 | 1,329 | 0 | 651 | 678 | 363 | 0 | 649 to 7,591 | 0 |
| 6,000, Phase 1's settings, node 1 silenced 20 s | 3 | 3 | 0 | 403 | 399 | 0 | 373 | 26 | 378 | 4 | 6,561 to 6,889 | 0 |

- First suspicion of the silenced node by each other node: 187, 179, 177, 176 ms (150 ms timers), 1,031 ms (1 s).
- All 34 elected faults: the same tickets logged by all three nodes, the highest ticket silenced, 1.6 to 19.8 s,
  elections 23 to 44 s apart; 31 under load. The 4 that gave up at 6,000 users per PC were all on client PC 2.
- 51 returns: no bid, plan, reply or takeover before current; applied at or past the highest index reported. No
  snapshot in any of the 106 cached runs.

### 3 December afternoon, in total

The session, the repeated use cases, the four network runs and the three failure runs: 9 runs, 5,357,083 reports sent,
5,320,910 answered, 36,173 gave up (28,077 in the collapse run; outside it 31 on client PCs 1 and 3 at 5,000 users per
PC, the rest on client PC 2), 0 unaccounted (`phase2_requests.py`); 8,812 checkpoints compared, 0 mismatches.

### Repeated use cases (2026-12-03, `runs/ph2repeat/1000/run-1`, 1,000 users per client PC, 5.5 minutes)

| Use case | Times | Result |
|---|---|---|
| Staged conflict, resolved by its owner | 20 | 20 entries opened, 20 resolves committed (10 challenger, 10 incumbents), open 1.09 to 1.20 s |
| Report while offline | 10 | 10 queued and answered on return, 0 expired, 89 to 235 ms |
| Directory on all three nodes | 13 | same answer from every node that answered; 4 with a node silenced, which gave no answer |
| The load | 459,455 reports | all answered, 0 gave up, 0 unaccounted; 1,926 checkpoints, 0 mismatches |

Each process (ps every 5 s): load programs 19 MB and 0.15 cores (client PC 1), 20 MB and 0.21 (client PC 2), 14 MB
and 0.06 (client PC 3); nodes 376 to 389 MB and 1.87 to 2.23 cores. Node memory grew from 170-176 MB at 150 s to
382-396 MB at the end (`resource_usage`).

### The directory's hard cases in the lab (measured window, per run, 5 runs)

| Cell | Registrations | Renewals | Revived | Expired | Renewals unknown |
|---|---|---|---|---|---|
| 100 users | 1,697 ± 47 | 9,756 ± 41 | 0 | 0 | 0 |
| 1,000 users | 15,892 ± 218 | 96,747 ± 195 | 3 ± 5 | 0 | 0 |
| 5,000 users | 43,327 ± 1,489 | 494,477 ± 4,027 | 357 ± 435 | 27 ± 67 | 27 ± 67 |
| 1,000, node silenced | 15,656 ± 140 | 96,071 ± 467 | 17 ± 17 | 0 | 0 |
| Outages 10% | 15,981 ± 301 | 93,729 ± 1,559 | 1 ± 3 | 503 ± 348 | 0 |
| Outages 30% | 15,848 ± 482 | 87,127 ± 2,104 | 25 ± 26 | 1,493 ± 561 | 0 |
| Outages of 5 s | 16,732 ± 335 | 93,746 ± 389 | 5 ± 5 | 2 ± 2 | 1 ± 1 |
| Outages of 20 s | 15,612 ± 724 | 86,891 ± 1,267 | 35 ± 31 | 1,436 ± 511 | 8 ± 5 |
| Outages of 45 s | 14,236 ± 605 | 78,172 ± 1,785 | 23 ± 15 | 823 ± 272 | 6 ± 5 |
| Lease of 5 s | 15,462 ± 165 | 189,805 ± 2,732 | 218 ± 299 | 7 ± 8 | 6 ± 7 |
| Lease of 40 s | 15,738 ± 154 | 19,498 ± 89 | 0 | 0 | 0 |

Superseded 0 in every run (no program restarted mid-run). The cached `directory_expired` is at the log's end and adds
the records that ran out after the load stopped.

### The peer link by PC pair (1,000 users per PC, runs 1 to 3)

| From, to | Client PC 1 | Client PC 2 | Client PC 3 |
|---|---|---|---|
| Client PC 1 | 6,781,293; 33.3 / 43.1 ms | 4,393,026; 39.7 / 58.0 | 40,996; 40.0 / 43.4 |
| Client PC 2 | 4,216,830; 42.8 / 57.9 | 2,119,530; 34.3 / 43.4 | 4,647; 46.9 / 60.5 |
| Client PC 3 | 354,839; 42.0 / 43.7 | 193,803; 49.6 / 60.6 | 13,058; 40.9 / 43.3 |

Messages a run; round trip p50 / p99. The ~40 ms is the datagram transport's 20 ms combining wait each way
(`COMBINE_WAIT`, D236, D246).

### Directory comparisons, recounted

`analyze.directory_states_compared` counts every log index any node logged. Recounted over the 90 sweep runs, only
310 of 49,067 logged positions were logged by two or more nodes, the same as the claims' 310, with 0 mismatches. The
state checkpoints (81,140 compared) chain every command, directory and claims commands included.

## Races in the election (2026-12-03, D528, `analysis/phase2_races.py`, whole runs)

| Users per PC | Runs | Window ms | All 3 bids % | 2 bids % | Own only % | Split % | Differ % | Planned twice % | Takeovers, suspected | Takeovers, backstop |
|---|---|---|---|---|---|---|---|---|---|---|
| 100 | 5 | 20.9 ± 0.0 | 76.3 ± 1.4 | 21.1 ± 1.1 | 2.6 ± 0.4 | 12.8 ± 0.8 | 15.4 ± 1.0 | 12.7 ± 1.0 | 0 ± 1 | 2 ± 4 |
| 1,000 | 5 | 20.9 ± 0.0 | 58.3 ± 0.8 | 34.1 ± 0.5 | 7.6 ± 0.4 | 28.5 ± 0.7 | 32.2 ± 0.8 | 27.9 ± 0.7 | 44 ± 20 | 178 ± 74 |
| 5,000 | 5 | 21.0 ± 0.0 | 44.6 ± 1.4 | 42.9 ± 0.8 | 12.6 ± 0.8 | 49.8 ± 1.8 | 53.5 ± 1.7 | 18.3 ± 0.6 | 6,572 ± 2,408 | 427,840 ± 8,182 |
| 1,000, node 1 slowed | 5 | 20.9 ± 0.0 | 47.8 ± 0.8 | 44.2 ± 0.5 | 8.0 ± 0.4 | 49.2 ± 0.9 | 51.9 ± 0.9 | 46.5 ± 0.8 | 66 ± 29 | 127 ± 67 |
| 1,000, elected faults | 3 | 20.9 ± 0.0 | 36.9 ± 5.0 | 50.9 ± 2.8 | 12.1 ± 3.5 | 39.7 ± 3.6 | 41.3 ± 3.3 | 38.3 ± 3.3 | 233 ± 236 | 346 ± 699 |
| 4,500, Phase 1's pool | 3 | 21.9 ± 0.1 | 35.0 ± 1.5 | 47.1 ± 0.9 | 17.9 ± 1.1 | 52.8 ± 2.8 | 56.2 ± 2.6 | 54.8 ± 1.1 | 736 ± 693 | 924 ± 377 |
| 5,000, Phase 1's settings | 1 | 61.4 | 92.8 | 7.2 | 0.1 | 3.9 | 4.4 | 3.9 | 0 | 0 |
| 9,000, Phase 1's settings | 1 | 62.6 | 85.0 | 14.7 | 0.3 | 9.8 | 11.3 | 9.9 | 0 | 0 |
| 1,000, node 1 slowed, again | 5 | 20.9 ± 0.0 | 48.4 ± 0.7 | 45.0 ± 0.7 | 6.7 ± 0.4 | 13.4 ± 1.1 | 14.9 ± 1.4 | 12.0 ± 0.4 | 8 ± 5 | 292 ± 664 |
| the same, queue only | 5 | 20.9 ± 0.0 | 48.8 ± 1.5 | 44.3 ± 1.3 | 7.0 ± 0.2 | 22.9 ± 0.6 | 24.2 ± 0.6 | 22.4 ± 0.3 | 44 ± 38 | 93 ± 80 |
| the same, CPU only | 5 | 20.9 ± 0.0 | 49.8 ± 0.5 | 43.5 ± 0.5 | 6.7 ± 0.6 | 19.9 ± 0.7 | 21.2 ± 0.9 | 17.5 ± 0.4 | 91 ± 93 | 2,028 ± 440 |

Rows "again", "queue only", "CPU only" are the score comparison below. Shares believed won against committed first:

| Users per PC | Runs | Node 1 won | Node 1 first | Node 2 won | Node 2 first | Node 3 won | Node 3 first |
|---|---|---|---|---|---|---|---|
| 100 | 5 | 5.8 ± 0.3 | 4.4 ± 0.4 | 46.4 ± 0.9 | 50.6 ± 0.6 | 47.8 ± 0.7 | 45.0 ± 0.4 |
| 1,000 | 5 | 15.6 ± 0.5 | 12.3 ± 0.6 | 41.4 ± 0.4 | 49.3 ± 0.5 | 43.0 ± 0.3 | 38.3 ± 0.8 |
| 5,000 | 5 | 34.1 ± 0.7 | 31.9 ± 0.9 | 30.2 ± 0.3 | 36.3 ± 1.0 | 35.7 ± 0.5 | 31.8 ± 0.6 |
| 1,000, node 1 slowed | 5 | 6.7 ± 0.3 | 4.9 ± 0.5 | 47.6 ± 0.2 | 50.6 ± 7.4 | 45.7 ± 0.3 | 44.5 ± 7.4 |
| 1,000, elected faults | 3 | 23.4 ± 6.7 | 22.5 ± 6.7 | 37.1 ± 8.3 | 41.4 ± 4.6 | 39.5 ± 3.2 | 36.1 ± 2.4 |
| 4,500, Phase 1's pool | 3 | 25.7 ± 1.3 | 24.2 ± 1.8 | 36.5 ± 1.5 | 49.2 ± 1.8 | 37.8 ± 0.5 | 26.7 ± 3.6 |
| 5,000, Phase 1's settings | 1 | 19.6 | 19.1 | 36.1 | 37.0 | 44.3 | 43.9 |
| 9,000, Phase 1's settings | 1 | 33.8 | 33.7 | 30.8 | 32.7 | 35.4 | 33.6 |
| 1,000, node 1 slowed, again | 5 | 4.8 ± 0.2 | 2.8 ± 0.2 | 45.4 ± 0.3 | 47.4 ± 0.7 | 49.8 ± 0.4 | 49.7 ± 0.6 |
| the same, queue only | 5 | 18.4 ± 0.2 | 6.9 ± 0.5 | 39.7 ± 0.3 | 46.5 ± 0.5 | 41.8 ± 0.4 | 46.6 ± 0.8 |
| the same, CPU only | 5 | 15.7 ± 0.6 | 5.6 ± 0.2 | 41.9 ± 0.9 | 47.9 ± 1.3 | 42.3 ± 0.9 | 46.5 ± 1.2 |

- Node 1 plans more slowly on the same processor model (`bid_sent.service_us` median 6.5 ms at 1,000 users per PC
  against 2.7 ms, 8.6 ms at 100); this, not the Wi-Fi, is why it bids high and wins little.
- Failed proposals a run at 1,000 users per PC: node 1 3,318, node 2 899, node 3 10,747 (143 offers, 294 claims, 163
  releases), matching the clients' offer and release timeouts (22.5 and 23.3 per 1,000) and claims queued (24.3).

## The election's score under imbalance (2026-12-03 evening, D527)

`ph2skew-1000` with only `score` changed, 5 runs each, interleaved, 22:37 to 00:00. Latency on client PCs 1 and 3
(client PC 2's p99 about 2.2 s under every score).

| Score | Runs | Node 1 won % | Node 1 first % | Node 2 first % | Node 3 first % | Split % | Planned twice % | Refused a run | Reports/s | p50 ms | p99 ms |
|---|---|---|---|---|---|---|---|---|---|---|---|
| expected wait | 5 | 4.8 ± 0.2 | 2.8 ± 0.2 | 47.4 ± 0.7 | 49.7 ± 0.6 | 13.4 ± 1.1 | 12.0 ± 0.4 | 123 ± 340 | 1,289 ± 3 | 100 ± 2 | 235 ± 8 |
| queue only | 5 | 18.4 ± 0.2 | 6.9 ± 0.5 | 46.5 ± 0.5 | 46.6 ± 0.8 | 22.9 ± 0.6 | 22.4 ± 0.3 | 0 ± 0 | 1,286 ± 4 | 101 ± 2 | 249 ± 6 |
| CPU only | 5 | 15.7 ± 0.6 | 5.6 ± 0.2 | 47.9 ± 1.3 | 46.5 ± 1.2 | 19.9 ± 0.7 | 17.5 ± 0.4 | 5,539 ± 1,065 | 1,275 ± 5 | 103 ± 2 | 1,688 ± 10 |

- 2,837,454 reports, all answered, 0 unaccounted; 13,256 checkpoints compared, 0 differing.
- CPU only: the refusals are node 1's (6,129 of 6,344 in run 1).

## Parameter sweeps (D457)

From `analysis/phase2_stream.py` over the 90 sweep runs (shared out over the six PCs, then joined on client PC 1),
`analysis/phase2_sweeps.py` for the figures and these rows. 2026-12-02 18:47 to 2026-12-03 04:54, paused 20:36 to 22:17 while
client PC 1's full disk was cleared by gzipping the logs; node and load programs of main `3fa4013` on all six PCs. 1,000 users
per client PC, 5 runs a point, the chosen value in bold. Each sweep's baseline ran in the same session: `ph2fanout-3` for
fan-out, hops, lease and programs, `ph2outage-20000` for outage and tries. Client PC 2's peer link (its Wi-Fi address,
10.40.1.240) was slow throughout: p99 180 to 680 ms to and from it, 43 ms between client PCs 1 and 3, about 58 ms in the final
series; its programs resent 343 reports a run against 18 and 19. Compare a sweep with its own baseline only.

### Gossip fan-out

| Fan-out | Zone reached (% of the zone's other programs) | Sends per update (copies sent) | Duplicates (per new delivery) | Age at delivery (ms, median) | Peer round trip (ms, p99) | Reports (ms, p99) | Runs |
|---|---|---|---|---|---|---|---|
| 1 | 18.3 ± 0.0 | 6.12 ± 0.01 | 0.16 ± 0.00 | 67.4 ± 0.7 | 125 ± 8 | 238 ± 8 | 5 |
| 2 | 47.2 ± 0.2 | 29.1 ± 0.1 | 1.08 ± 0.01 | 283 ± 21 | 163 ± 6 | 267 ± 8 | 5 |
| **3** | 34.7 ± 0.8 | 33.2 ± 0.7 | 1.45 ± 0.02 | 1,889 ± 42 | 185 ± 10 | 292 ± 9 | 5 |
| 5 | 16.3 ± 1.0 | 28.7 ± 1.5 | 1.86 ± 0.06 | 3,405 ± 231 | 565 ± 26 | 396 ± 80 | 5 |

### Gossip hop limit

| Hop limit | Zone reached (% of the zone's other programs) | Hops travelled (mean) | Sends per update (copies sent) | Duplicates (per new delivery) | Age at delivery (ms, median) | Reports (ms, p99) | Runs |
|---|---|---|---|---|---|---|---|
| 1 | 31.5 ± 0.0 | 0.68 ± 0.00 | 11.8 ± 0.0 | 0.29 ± 0.00 | 33.6 ± 0.7 | 281 ± 16 | 5 |
| 3 | 38.9 ± 4.6 | 1.52 ± 0.01 | 30.4 ± 3.4 | 1.18 ± 0.12 | 1,396 ± 166 | 306 ± 68 | 5 |
| **7** | 34.7 ± 0.8 | 2.05 ± 0.01 | 33.2 ± 0.7 | 1.45 ± 0.02 | 1,889 ± 42 | 292 ± 9 | 5 |
| 12 | 33.7 ± 0.6 | 2.10 ± 0.02 | 32.5 ± 0.6 | 1.44 ± 0.02 | 1,932 ± 21 | 282 ± 12 | 5 |

### Presence lease

| Lease | Renewals (a second, at the cloud) | All operations (a second, at the cloud) | Renewal latency (ms, p99) | Report latency (ms, p99) | Node CPU (cores, mean) | Node network (KB/s) | Runs |
|---|---|---|---|---|---|---|---|
| 5 | 1,899 ± 161 | 4,045 ± 145 | 147 ± 4 | 297 ± 26 | 1.92 ± 0.01 | 623 ± 6 | 5 |
| **10** | 990 ± 44 | 3,098 ± 45 | 163 ± 3 | 292 ± 9 | 1.96 ± 0.03 | 590 ± 6 | 5 |
| 20 | 441 ± 39 | 2,605 ± 28 | 149 ± 10 | 276 ± 21 | 1.90 ± 0.06 | 584 ± 12 | 5 |
| 40 | 202 ± 23 | 2,379 ± 24 | 141 ± 5 | 268 ± 10 | 1.89 ± 0.05 | 577 ± 14 | 5 |

### Programs per client PC

| Programs | Report latency (ms, p99) | Peer latency (ms, median) | Client PC CPU (% busy, p95) | Zone reached (% of the zone's other programs) | Peer sends (a second, all programs) | Whole zone reached (% of updates) | Runs |
|---|---|---|---|---|---|---|---|
| 5 | 208 ± 11 | 39.8 ± 0.2 | 19.0 ± 1.2 | 80.5 ± 0.9 | 98,928 ± 437 | 19.8 ± 0.7 | 5 |
| **10** | 292 ± 9 | 41.3 ± 0.1 | 12.7 ± 0.4 | 34.7 ± 0.8 | 84,314 ± 1,322 | 0.46 ± 0.18 | 5 |
| 20 | 226 ± 5 | 40.6 ± 0.1 | 13.8 ± 1.3 | 26.6 ± 1.2 | 129,778 ± 435 | 0.01 ± 0.01 | 5 |
| 40 | 276 ± 7 | 40.6 ± 0.1 | 15.1 ± 1.7 | 13.2 ± 0.1 | 132,739 ± 648 | 0 | 5 |

### Outage length

| Outage | Reconciliation (s, median) | Reports queued offline (a run) | Updates held for peers (thousands a run) | Claims to reconcile (a run) | Offline claims resent (a run) | Answered unknown (a run) | Runs |
|---|---|---|---|---|---|---|---|
| 5 | 3.66 ± 0.62 | 3,091 ± 717 | 2,667 ± 57 | 109 ± 42 | 261 ± 66 | 73.8 ± 16.0 | 5 |
| **20** | 14.4 ± 1.2 | 13,429 ± 4,706 | 2,466 ± 176 | 419 ± 186 | 1,189 ± 175 | 612 ± 119 | 5 |
| 45 | 29.1 ± 4.1 | 25,886 ± 6,146 | 2,490 ± 103 | 0 | 1,848 ± 603 | 1,851 ± 603 | 5 |

### Tries per peer message

| Tries | Acknowledged (% of peer messages) | Sends (a second, all programs) | Failed (peer messages a run) | Updates held for peers (thousands a run) | Peer round trip (ms, p99) | Reports (ms, p99) | Runs |
|---|---|---|---|---|---|---|---|
| 1 | 94.3 ± 2.0 | 56,185 ± 9,153 | 402,178 ± 90,160 | 2,804 ± 101 | 180 ± 17 | 311 ± 47 | 5 |
| **3** | 96.6 ± 1.7 | 47,942 ± 10,189 | 184,740 ± 56,242 | 2,466 ± 176 | 398 ± 234 | 331 ± 64 | 5 |
| 5 | 97.1 ± 1.5 | 45,402 ± 13,332 | 141,622 ± 42,479 | 2,316 ± 240 | 310 ± 224 | 280 ± 18 | 5 |

Findings:

- **A zone's peer list is the same 16 programs everywhere.** `discover` returns at most 16 records, one per program first,
  in client-ID order (D321, D288, D357), so every program lists the 16 lowest-numbered programs of a zone: at 10 programs a
  PC, client PC 1's ten and 20000-20005; client PC 3's programs get almost no copies (one baseline run: PC 1 sent 3.3 million
  copies to PC 2 and 31,521 to PC 3). Coverage follows 16 / (3 x programs - 1): 26.6% at 20 programs (bound 27.1%), 13.2% at
  40 (13.4%); at 5 programs (15 in all) 80.5%, and peer sends spread evenly over the three PCs.
- **Fan-out 2 beats 3 in the lab**: 47.2% of the zone against 34.7%, 1.08 duplicates per new copy against 1.45, median age
  283 ms against 1,889 ms. Past 2 the sends per update stop growing (29, 33, 29) as copies queue behind each program's 256 in
  flight (D362). D345's simulation had no 16-program list, no in-flight limit and no slow link.
- **Hop limit**: 3, 7 and 12 reach the same share (38.9 ± 4.6, 34.7, 33.7%); copies stop at about 2 hops.
- **Lease**: renewals ~ 3 x 3,000 / lease (1,899, 990, 441, 202 a second); no latency, CPU or network cost from 5 to 40 s.
- **Outage**: at 45 s every offline claim resent found its offer ended (60 s offers, D441): 1,848 speculative, 1,851 unknown,
  0 to reconciliation; 28% unknown at 5 s and 51% at 20 s.
- **30 reports "unaccounted" at 45 s** (runs 2, 3, 4: 12, 16, 2): each was sent once and then its program went offline, or was
  still resending its outbox, when the run ended; all 30 are in that program's outbox file at the end, where the load program
  leaves an outage still on when it stops. Not lost.
- **Tries**: 1 try fails 402k peer messages a run, 3 fail 185k, 5 fail 142k (the last step within the spread).

## The end-to-end session on the six PCs (2026-12-03)

One session of 10 minutes, 13:47 to 13:58, at `ph2users-100`'s settings (100 users per client PC, the lifecycle on), with
the page on client PC 1 (client ID 11) driven through its API in the order of `docs/demo.md`'s end-to-end session. Logs in
`runs/ph2session/100/run-1`; the page's answers in the session's driver log. Not a measured cell, and not in the totals.

| Step | What the session showed |
|---|---|
| Scene 1 | The page's three reports planned by nodes 2, 3 and 2, first try, 83 to 102 ms. Bid wins in the minute before the skew: nodes 1, 2, 3 at 4.6%, 44.4%, 51.0% |
| Scene 2, node 2 at five times the work for 60 s | Node 2's wins fell to 6.0%, node 3's rose to 81.9%; back to 38.9% for node 2 in the minute after scene 3 |
| Scenes 3 and 4, node 3 silenced for 20 s | Suspected by nodes 1 and 2 after 191 and 175 ms (`silent_ms`); the page's two reports answered by node 2, first try, 99 and 107 ms; node 3 `rejoined` with `recovery_us` 148,589 and served at the next 2 s poll |
| Scenario 5 | Zone 3: 16 records from each node, read at log indexes 33,679, 33,679 and 33,681, "same answer from 3 nodes"; capability Medical: 13 records, the same; node 2 silenced from the page for 8 s: no answer from it, "same answer from 2 nodes"; back (`recovery_us` 67,925): "same answer from 3 nodes" |
| Scenario 6 | Following zone 2: the panel's 50 newest updates 20 s later, incident summaries and assignments, from 18 programs on all three client PCs, 0 to 4 hops |
| Scenario 7 | Report queued at once under its ID; back online: sent 1, answered 1, expired 0, failed 0, in 136 ms |
| Scenario 8, twice | Offer at log index 44,499, incumbent token 44,532, entry 44,547 opened on return (speculative), resolved by the owner for the challenger at 45,429, 4.13 s after it opened on node 1's clock; then offer 45,904, token 45,925, entry 45,956, kept for the incumbents at 46,845, 4.11 s on node 3's clock |
| After | 82,923 reports from the load programs, all answered, 0 gave up, 0 unaccounted (`phase2_requests.py`); state checkpoints equal at all 1,341 log positions two or more nodes logged; directory and claims digests equal at the 5 positions each two nodes shared |

## Totals

| | Phase 2 cells | Stress and extra runs | Parameter sweeps | Phase 1 scenarios again |
|---|---|---|---|---|
| Runs | 50 | 61 | 90 | 15 |
| Simulated users, most at once | 15,000 | 39,000 | 3,000 | -- |
| Requests sent | 10,433,376 | 40,387,304 | 17,369,170 | 14,742,164 |
| Answered | 10,431,181 | 40,184,610 | 17,369,140 | 14,742,164 |
| Gave up after all retries | 2,195 | 202,694 | 0 | 0 |
| Still in an outbox when the run ended | 0 | 0 | 30 | -- |
| Unaccounted for | 0 | 0 | 0 | 0 |
| Phase 2 actions | 17,130,849 | -- | 28,137,561 | -- |
| Digest checkpoints compared | 43,632 | 48,872 | 81,140 | 8,514 |
| Digest mismatches | 0 | 0 | 0 | 0 |
| Directory digest mismatches | 0 | 2 (one node's copy in `ph2light-12000`, repaired) | 0 | -- |
| Claims digest mismatches | 0 | 2 (the same) | 0 | -- |

The 3 December runs come on top: the afternoon's 9 (5,357,083 sent, 36,173 gave up, all on client PC 2, 0 unaccounted,
8,812 checkpoints, 0 mismatches) and the evening's 15 of the score comparison (2,837,454 sent, all answered, 0
unaccounted, 13,256 checkpoints, 0 mismatches). 240 runs in all; without the Phase 1 scenarios, 225 runs and 76,384,387
reports.

## Phase 1 scenarios on the Phase 2 build

The regress mode of the Phase 1 runner (D449), repeats 21 and 22, on the same build; `analysis/phase1/phase1_analyze.py runs/p2regress`. The comparison with Phase 1 is Table `tab:regression` in `09-results.tex`.
