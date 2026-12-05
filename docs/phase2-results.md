# Phase 2 results (full profile)

**Reruns with every PC on the performance power profile (D531).** Until 2026-12-04 node 1 and client PCs 2 and 3 ran on
Ubuntu's "balanced" profile, nodes 2 and 3 on "performance"; below stress load node 1 planned about 3x slower and won few
bids. The ten Phase 2 cells, `ph2skew-1000` and the three score cells (`ph2polwait`, `ph2polqueue`, `ph2polcpu`) ran
again on 2026-12-04 13:41 to 17:23, 3 runs a cell, full profile, a round of every cell per run number, on main `3fa4013`
(the runs' `commit.txt` reads `673413e`, which differs only in docs and analysis). The tables of those cells below are the
reruns (`analysis/out/phase2/summary.csv`, `analysis/out/perf/*.log`); the earlier runs' figures are in
`analysis/out/powersave/`. Batch 2, the six sweeps of `experiments/phase2-sweeps.list` with `ph2fault-100`,
`ph2fault-1750` and `ph2random-1000`, ran again 2026-12-04 20:42 to 2026-12-05 01:49, 3 runs a cell, same build and order
(`analysis/out/phase2-sweeps/summary.csv`; the three extra cells from their cached run JSONs in `analysis/out/phase2/runs`,
`analysis/out/phase2-failover`, `analysis/out/phase2-races`). `ph2random-1000` now ran the full profile's 120 s, not 300 s.
Batch 2's whole-run request totals, the directory's hard-case rows of the outage and lease sweeps and the sweeps'
directory recount are in too (`analysis/out/perf/requests-sweeps.log`, `requests-extra.log`, `dir_window-b2.log`,
`dir_recount-b2.log`). Sections marked PENDING-RERUN still hold the earlier runs: the stress series (batch 3), and the
Phase 1 scenarios, network runs, repeated use cases and session (batch 4).

| Users per PC | Plan time ms, nodes 1/2/3, before -> after | Node 1 won %, before -> after | Report p50 ms | Report p99 ms |
|---|---|---|---|---|
| 100 | 8.5/2.7/2.7 -> 2.69/2.67/2.68 | 5.8 -> 33.1 | 91 -> 94 | 166 -> 180 |
| 1,000 | 6.7/2.7/2.7 -> 2.70/2.72/2.70 | 15.6 -> 33.9 | 95 -> 96 | 210 -> 217 |
| 5,000 | 3.0/3.2/3.0 -> 2.94/3.19/2.95 | 34.1 -> 35.4 | 1,739 -> 1,739 | 14,928 -> 14,448 |

Plan time is `bid_sent.service_us`, the median per node (`analysis/out/perf/service.log` after). With node 1 slowed 5x
(`ph2skew-1000`) its plans took 13.1 ms against 2.7 ms.

The earlier record: from `analysis/phase2_stream.py` over the final series on client PC 1, 2026-11-29: 5 runs per cell, 30 s warm-up and 120 s measured, mean ± 95% interval (Student t). The build is `lab-final` (`450e6a9`): main `8c7b87b` with D382 (a release settles waiting conflicts) and D452 (the server-failure cell). Client PCs 2 and 3 wired, nodes 1 and 3 on the lab Wi-Fi. Counts of mismatches are totals over the runs. The LaTeX tables in `docs/report/phase2/sections/09-results.tex` are typed from these.

## Scenario 5: discovery and presence

| Users per PC | Discovery client p50 ms | client p99 ms | node p50 ms | Register p50 ms | Converged p50 ms | Converged p99 ms | Directory mismatches |
|---|---|---|---|---|---|---|---|
| 100 | 42.1 ± 0.1 | 53.3 ± 0.9 | 0.01 | 24.1 ± 1.5 | 27.6 ± 1.3 | 115.6 ± 53.4 | 0 |
| 1,000 | 32.5 ± 0.3 | 53.2 ± 1.1 | 0.04 ± 0.00 | 33.7 ± 4.7 | 39.0 ± 4.7 | 183.4 ± 9.6 | 0 |
| 5,000 | 29.0 ± 0.4 | 52.6 ± 1.4 | 0.22 ± 0.00 | 43.2 ± 10.1 | 49.8 ± 10.2 | 208.5 ± 60.8 | 0 |

## Scenario 5 under a server failure (1,000 users per PC)

| Run | Reports answered/s | Gave up | Report p99 ms | Discovery client p50 ms | client p99 ms | Converged p99 ms | Directory mismatches |
|---|---|---|---|---|---|---|---|
| No fault | 1,331 ± 8 | 0.0 | 217 ± 13 | 32.5 ± 0.3 | 53.2 ± 1.1 | 183.4 ± 9.6 | 0 |
| Node silenced 20 s | 1,332 ± 4 | 0.0 | 211 ± 9 | 32.3 ± 0.3 | 52.8 ± 0.9 | 169.2 ± 18.6 | 0 |

## Scenario 6: P2P link and zone gossip

| Users per PC | Round trip p50 ms | Round trip p99 ms | Acknowledged | Coverage | Duplicates per delivery | Sends per update | Hops, mean |
|---|---|---|---|---|---|---|---|
| 100 | 42.1 ± 0.0 | 53.9 ± 1.7 | 100.0 ± 0.0% | 50.9 ± 0.5% | 2.12 ± 0.00 | 47.26 ± 0.48 | 1.48 ± 0.01 |
| 1,000 | 37.2 ± 0.2 | 55.2 ± 0.6 | 99.9 ± 0.1% | 48.0 ± 1.0% | 1.76 ± 0.01 | 44.87 ± 0.87 | 1.93 ± 0.01 |
| 5,000 | 38.7 ± 2.0 | 57.5 ± 0.4 | 100.0 ± 0.0% | 19.0 ± 0.4% | 1.08 ± 0.01 | 19.50 ± 0.36 | 1.86 ± 0.01 |

## Scenario 6: the cloud against P2P

| Users per PC | Reports answered/s | P2P sends/s | Cloud client port KB/s | Cloud bytes per report | Cloud over clients' cloud sockets |
|---|---|---|---|---|---|
| 100 | 134 ± 1 | 12,780 ± 178 | 161 ± 4 | 1,199 | 1.000 ± 0.001 |
| 1,000 | 1,331 ± 8 | 118,708 ± 1,019 | 945 ± 6 | 710 | 1.000 ± 0.000 |
| 5,000 | 3,203 ± 25 | 122,312 ± 3,166 | 2,313 ± 22 | 722 | 1.000 ± 0.001 |

## Scenario 7: reports made offline

| Outage chance/min | Offline share | Outages | Reports queued | Answered on return | Expired | Reconciliation p50 ms | p99 ms |
|---|---|---|---|---|---|---|---|
| 0% | 0% | 0.0 | 0 | 0 | 0 | -- | -- |
| 10% | 3.0% | 5.3 ± 5.7 | 4,719 ± 5,485 | 5,123 ± 5,557 | 0 | 10,610 ± 4,701 | 49,991 ± 3,442 |
| 30% | 9.8% | 17.7 ± 3.8 | 15,405 ± 1,926 | 17,142 ± 4,482 | 0 | 13,314 ± 1,143 | 73,433 ± 53,524 |

The reconciliation delay is the reports' resend, 16 at a time (`reconcile_reports_p50_ms` 6.2 to 6.6 s in all 6 runs),
then the claims', one at a time (`reconcile_claims_p50_ms` 4.8 to 8.2 s). A claim with no answer holds the rest for its
call budget, about 36 s (1 to 2 claims a run got none at 10%, 5 to 13 at 30%), which gives the p99 of 49 to 87 s. In the
runs of 2026-11-29 two runs at 30% had a claims median of 39 s; none of the reruns did.

The page in the end-to-end session was offline 10 s: 29 programs held 1,033 updates for it, all delivered after its
return, the first 0.36 s after, the median 2.04 s, the last 5.36 s.

Queued and answered are counted in the measured time, so a report queued in the warm-up and answered after it is in the
answered column only. Over whole runs (every client log, 2026-12-03) the two are equal in each of the 10 runs with outages
of 2026-11-29: 29,557 queued and answered at 10%, 86,803 at 30%. In the reruns every report sent was answered (0 gave up,
0 unaccounted, `phase2_requests.py`).

## Scenario 7: held updates and offline claims

| Outage chance/min | Updates held | Delivered later | Dropped too old | limit | obsolete | refused | Claims queued | Reconciling on return |
|---|---|---|---|---|---|---|---|---|
| 0% | 2,101,630 ± 44,951 | 84,954 ± 22,362 | 0 | 2,040,162 ± 49,339 | 50 ± 16 | 0 | 220.3 ± 93.3 | 0.0 |
| 10% | 2,273,873 ± 340,363 | 77,018 ± 35,762 | 0 | 2,226,539 ± 345,426 | 115 ± 31 | 0 | 544.0 ± 561.1 | 111.0 ± 167.8 |
| 30% | 2,377,645 ± 120,111 | 55,691 ± 32,787 | 0 | 2,332,923 ± 150,062 | 219 ± 68 | 0 | 1,289.3 ± 184.6 | 523.0 ± 326.8 |

Updates are held for a peer that answers busy or whose tries all fail, not only for one that is offline, so there are holds
with no outages: the zone's copies over each program's 256 in flight. The outcomes can exceed the holds: an update held in the
warm-up is counted only when let go, and one pushed out over the limit while a redelivery round was already sending it is
counted as dropped and as delivered (2,436 such updates in one program's log of the 0% cell, run 1).

## Scenario 8: claims and conflicts

| Claim delay ms | Claims/s | Granted | Refused online per 1,000 | Reconciling per 1,000 | Claim p50 ms | p99 ms | Claims mismatches |
|---|---|---|---|---|---|---|---|
| 0 | 77.7 | 5,782 ± 1,346 | 380.2 | 0.0 | 35.4 ± 4.3 | 141.8 ± 22.3 | 0 |
| 500 | 76.4 | 5,936 ± 565 | 344.7 | 0.0 | 33.9 ± 7.5 | 138.4 ± 14.0 | 0 |
| 2,000 | 60.0 | 4,908 ± 867 | 288.9 | 0.0 | 34.4 ± 5.6 | 136.2 ± 20.3 | 0 |

The refusals fall as the delay grows because the delay lowers the pressure on the units, not because the news is newer: a
responder's news has no fill level, so its age shows only as claims on offers already ended, answered unknown, 3.0, 73.0 and
219.3 a run. Claims a run fell from 9,321.0 to 9,170.0 and 7,204.0, refusals from 3,535.7 to 3,160.7 and 2,077.3, while
providers made 500 to 530 offers a run in each cell.

## Scenario 8: who settled each conflict

Whole runs, replayed in log order from every node's `claim_conflict` (reconciliation_opened) and `reconciliation_resolved`,
deduplicated by log index; open at the end from the last `claims_state`. A claimant holds one entry per offer, so its later
claim on the same offer replaces the entry. Settled and open add up to the entries at 10%, and at 30% but for 3.7 a run
whose opening the proposer did not log. In the measured time only, the analysis counts 114.7 and 516.7 claims sent to
reconciliation.

| Cell | Claims sent to reconciliation | Replacing the claimant's own entry | Entries | Settled by a release | Resolved by the owner | Open at the end |
|---|---|---|---|---|---|---|
| Outages 10% | 114.7 ± 160.5 | 24.7 ± 74.0 | 90.0 ± 86.6 | 28.7 ± 23.5 | 0.0 | 61.3 ± 70.7 |
| Outages 30% | 517.3 ± 326.1 | 115.3 ± 213.3 | 402.0 ± 124.1 | 104.3 ± 6.3 | 0.0 | 301.3 ± 113.8 |
| Delay 0 ms | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| Delay 500 ms | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| Delay 2,000 ms | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |

## Scenario 9: throughput and latency

| Users per PC | Users in all | Reports answered/s | Gave up | Mean ms | p50 ms | p95 ms | p99 ms | Phase 2 actions/s |
|---|---|---|---|---|---|---|---|---|
| 100 | 300 | 134 ± 1 | 0.0 | 97 ± 5 | 94 ± 2 | 135 ± 32 | 180 ± 45 | 279 ± 3 |
| 1,000 | 3,000 | 1,331 ± 8 | 0.0 | 104 ± 3 | 96 ± 3 | 160 ± 17 | 217 ± 13 | 2,636 ± 7 |
| 5,000 | 15,000 | 3,203 ± 25 | 342.3 ± 56.0 | 2,004 ± 12 | 1,739 ± 6 | 7,215 ± 73 | 14,448 ± 27 | 7,339 ± 112 |

## Scenario 9: resources

| Users per PC | Node cores | Node queue mean | Node memory MB | Node network MB/s | Node queue highest | Client PC CPU busy p95 | Client PC memory free lowest MB |
|---|---|---|---|---|---|---|---|
| 100 | 0.2 ± 0.0 | 0 | 34 ± 0 | 0.3 ± 0.0 | 0 | 0.02 ± 0.01 | 10,669 ± 155 |
| 1,000 | 1.6 ± 0.2 | 1 ± 0 | 189 ± 5 | 0.6 ± 0.1 | 15 ± 21 | 0.10 ± 0.02 | 10,642 ± 142 |
| 5,000 | 4.5 ± 0.4 | 49 ± 4 | 490 ± 3 | 1.3 ± 0.1 | 64 ± 0 | 0.13 ± 0.04 | 10,503 ± 141 |


<!-- PENDING-RERUN (D531) -->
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

The failure rows and the elected faults are the reruns of 2026-12-04/05; the pool and tuned rows of the second table <!-- PENDING-RERUN (D531) -->.

| Users per PC | Runs | Operations/s | Detected ms | p99 before ms | p99 during ms | p99 after ms | Recovery ms | Rejoins confirmed | Gave up | Mismatches |
|---|---|---|---|---|---|---|---|---|---|---|
| 100 | 3 | 308 ± 4 | 184 ± 19 | 169 ± 17 | 112 ± 16 | 155 ± 20 | 74 ± 23 | 3 of 3 | 0 | 0 |
| 1,000 (2026-12-04) | 3 | 3,194 ± 203 | 176 ± 5 | 215 ± 8 | 163 ± 71 | 214 ± 22 | 543 ± 152 | 3 of 3 | 0 | 0 |
| 1,750 | 3 | 5,250 ± 1,573 | 177 ± 6 | 219 ± 41 | 8,607 (266, 23,775, 1,781) | 234 ± 61 | 727 ± 1,235 | 3 of 3 | 0 | 0 |
| 1,000, elected faults (16) | 3 | 3,085 ± 227 | 177 ± 5 | -- | -- | -- | 233 ± 181 | 16 of 16 | 0 | 0 |

| Users per PC | Runs | Bid rounds/s | Window ms | Node 1 % | Node 2 % | Node 3 % | Fairness | Bid msgs/report | All msgs/report |
|---|---|---|---|---|---|---|---|---|---|
| 100 | 3 | 135 | 20.9 | 30.9 ± 8.7 | 35.7 ± 5.4 | 33.4 ± 5.2 | 0.99 | 2.36 | 9.03 |
| 1,000 | 3 | 1,333 | 20.9 | 31.3 ± 2.7 | 36.1 ± 2.5 | 32.6 ± 5.2 | 1.00 | 0.35 | 2.17 |
| 5,000 | 3 | -- | -- | 31.7 ± 2.8 | 34.4 ± 0.7 | 33.9 ± 3.5 | 1.00 | 0.16 | 1.54 |
| 4,500, Phase 1's pool | 3 | -- | -- | 26.6 ± 0.9 | 47.8 ± 1.6 | 25.6 ± 2.5 | 0.91 | 0.08 | 1.62 |
| 9,000, Phase 1's settings | 1 | -- | -- | 34.1 | 32.7 | 33.2 | 1.00 | 0.04 | 1.15 |
| 1,000, node 1 slowed 5x | 3 | 1,336 | 20.9 | 3.8 ± 0.8 | 48.9 ± 2.0 | 47.3 ± 2.5 | 0.72 | 0.35 | 2.08 |

The users and slowed-node rows are the reruns of 2026-12-04. In the slowed-node rerun node 1's plans took 13.1 ms against
2.7 ms; p99 200 ms against 217 ms for `ph2users-1000`, 0 gave up.

`ph2fault-1750` run 2 fell behind while node 1 was away: the log advanced 439 entries in the 20 s (7,296 and 8,209 in runs 1
and 3), 183 reports/s answered during against 2,320 before, `during_p50_ms` 19,753, `plans_refused` 2,069,
`takeovers_backstop` 3,780, 0 gave up, no node degraded; p99 after 209 ms. Why is not established (the raw node logs were
not read while the stress series ran). Elected faults: 1,326 reports/s against 1,331 for `ph2users-1000`; 5, 5 and 6
faults, 15 under load; fault-election messages 0.00016 per report; fairness 0.98.

<!-- PENDING-RERUN (D531) -->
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
| 100, node 1 silenced 20 s | 3 | 3 | 0 | 2 | 2 | 0 | 1 | 1 | 1 | 0 | 3,968 to 4,024 | 0 |
| 1,000, node 1 silenced 20 s (2026-12-04) | 3 | 3 | 0 | 114 | 114 | 0 | 80 | 34 | 69 | 0 | 7,100 to 7,976 | 0 |
| 1,750, node 1 silenced 20 s | 3 | 3 | 0 | 234 | 231 | 3 | 63 | 171 | 51 | 0 | 439 to 8,209 | 0 |
| 1,000, elected faults | 3 | 16 | 16 | 367 | 364 | 3 | 239 | 128 | 120 | 0 | 247 to 6,567 | 0 |
| 6,000, Phase 1's settings, node 1 silenced 20 s | 3 | 3 | 0 | 403 | 399 | 0 | 373 | 26 | 378 | 4 | 6,561 to 6,889 | 0 |

The 100, 1,750 and elected rows are the reruns of 2026-12-04/05 (run-4 and run-5 JSONs of 2026-12-01 left out); the 6,000 row <!-- PENDING-RERUN (D531) --> (batch 3).

- First suspicion of the silenced node by each other node: 188, 175, 179, 179 ms (150 ms timers), 1,031 ms (1 s).
- All 16 elected faults: the highest ticket silenced (from the victim's `fault_election` line; equality on all three
  nodes was checked on the 34 rounds of 2026-12-01 only), 1.0 to 16.6 s, silences 22 to 40 s apart; 15 under load;
  suspected by both others after 156 to 194 ms; every return confirmed. The 4 that gave up at 6,000 users per PC were all on
  client PC 2.
- 6 interrupted requests (3 at 1,750, 3 elected) were answered by the silent node after it was current again.
- 28 returns: no bid, plan, reply or takeover before current; applied at or past the highest index reported. No
  snapshot in any of the 106 cached runs, nor in the 105 reruns.

<!-- PENDING-RERUN (D531) -->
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

### The directory's hard cases in the lab (measured window, per run, 3 runs a row; the first six rows of 2026-12-04, the sweeps' rows of 2026-12-04/05)

| Cell | Registrations | Renewals | Revived | Expired | Renewals unknown |
|---|---|---|---|---|---|
| 100 users | 1,704 ± 104 | 9,749 ± 59 | 0 | 0 | 0 |
| 1,000 users | 15,831 ± 266 | 96,322 ± 778 | 19 ± 63 | 0 | 0 |
| 5,000 users | 43,999 ± 624 | 496,431 ± 2,541 | 70 ± 112 | 5 ± 22 | 5 ± 22 |
| 1,000, node silenced | 15,829 ± 642 | 96,359 ± 1,036 | 13 ± 26 | 0 | 0 |
| Outages 10% | 16,161 ± 1,030 | 93,923 ± 4,395 | 12 ± 26 | 509 ± 631 | 0 |
| Outages 30% | 16,248 ± 662 | 87,329 ± 1,072 | 4 ± 9 | 1,652 ± 201 | 3 ± 11 |
| Outages of 5 s | 17,261 ± 511 | 94,340 ± 773 | 1 ± 4 | 0 | 0 |
| Outages of 20 s | 16,250 ± 897 | 87,253 ± 498 | 6 ± 24 | 1,637 ± 137 | 0 |
| Outages of 45 s | 15,044 ± 830 | 80,249 ± 1,698 | 1 ± 3 | 859 ± 412 | 0 |
| Lease of 5 s | 15,939 ± 298 | 193,467 ± 521 | 153 ± 353 | 0 | 0 |
| Lease of 40 s | 16,170 ± 688 | 19,298 ± 348 | 0 | 0 | 0 |

Superseded 0 in every run (no program restarted mid-run). Sweeps' rows from `analysis/out/perf/dir_window-b2.log`; in the
45 s outage runs the directory ended with 2,845, 2,800 and 2,978 records (programs still offline at the end). The cached `directory_expired` is at the log's end and adds
the records that ran out after the load stopped.

### The peer link by PC pair (1,000 users per PC, the 3 runs of 2026-12-04)

| From, to | Client PC 1 | Client PC 2 | Client PC 3 |
|---|---|---|---|
| Client PC 1 | 6,736,806; 33.6 / 42.9 ms | 4,451,669; 39.2 / 57.1 | 34,824; 38.6 / 43.2 |
| Client PC 2 | 4,248,896; 42.3 / 57.1 | 2,137,157; 34.4 / 43.1 | 7,559; 46.8 / 58.1 |
| Client PC 3 | 337,334; 41.9 / 43.5 | 196,684; 48.9 / 59.8 | 10,212; 41.1 / 43.2 |

Messages a run (mean of 3, a run with none counting 0); round trip p50 / p99, the column to client PC 3 over runs 1 and 2
(run 3 sent one message from PC 1 and none from PCs 2 and 3). The ~40 ms is the datagram transport's 20 ms combining wait each way
(`COMBINE_WAIT`, D236, D246).

### Directory comparisons, recounted

`analyze.directory_states_compared` counts every log index any node logged. Recounted over the 54 sweep runs of 2026-12-04/05
(`analysis/phase2_extra/dir_recount.py`, `analysis/out/perf/dir_recount-b2.log`), only 173 of 28,154 logged positions were
logged by two or more nodes, the same as the claims' 173, with 0 mismatches. The state checkpoints (48,002 compared) chain
every command, directory and claims commands included. The 90 earlier sweep runs of 2026-12-02/03: 310 of 49,067, the same
for the claims, 0 mismatches; 81,140 checkpoints.

## Races in the election (2026-12-03, D528, `analysis/phase2_races.py`, whole runs)

The 100, 1,000, 5,000, slowed, again, queue only and CPU only rows are the reruns of 2026-12-04, 3 runs each, and the
elected faults those of 2026-12-04/05; the pool and tuned rows <!-- PENDING-RERUN (D531) -->.

| Users per PC | Runs | Window ms | All 3 bids % | 2 bids % | Own only % | Split % | Differ % | Planned twice % | Takeovers, suspected | Takeovers, backstop |
|---|---|---|---|---|---|---|---|---|---|---|
| 100 | 3 | 20.9 ± 0.0 | 75.1 ± 5.2 | 22.3 ± 4.6 | 2.5 ± 0.6 | 16.5 ± 2.4 | 19.2 ± 2.8 | 17.0 ± 1.3 | 0 ± 0 | 1 ± 3 |
| 1,000 | 3 | 20.9 ± 0.0 | 59.6 ± 2.9 | 33.4 ± 2.1 | 7.0 ± 0.8 | 31.3 ± 1.9 | 34.5 ± 1.9 | 31.2 ± 1.6 | 65 ± 44 | 192 ± 127 |
| 5,000 | 3 | 21.0 ± 0.0 | 49.9 ± 0.9 | 39.7 ± 0.7 | 10.4 ± 0.4 | 44.6 ± 0.6 | 48.4 ± 0.6 | 17.5 ± 0.5 | 4,601 ± 2,334 | 439,230 ± 3,012 |
| 1,000, node 1 slowed | 3 | 20.9 ± 0.0 | 61.5 ± 5.6 | 31.8 ± 4.5 | 6.7 ± 1.2 | 24.0 ± 4.2 | 27.5 ± 4.4 | 22.8 ± 2.0 | 24 ± 76 | 100 ± 145 |
| 1,000, elected faults | 3 | 20.9 ± 0.0 | 50.3 ± 10.0 | 40.3 ± 6.6 | 9.4 ± 3.5 | 27.9 ± 4.3 | 30.4 ± 4.1 | 28.2 ± 3.3 | 78 ± 62 | 551 ± 1,372 |
| 4,500, Phase 1's pool | 3 | 21.9 ± 0.1 | 35.0 ± 1.5 | 47.1 ± 0.9 | 17.9 ± 1.1 | 52.8 ± 2.8 | 56.2 ± 2.6 | 54.8 ± 1.1 | 736 ± 693 | 924 ± 377 |
| 5,000, Phase 1's settings | 1 | 61.4 | 92.8 | 7.2 | 0.1 | 3.9 | 4.4 | 3.9 | 0 | 0 |
| 9,000, Phase 1's settings | 1 | 62.6 | 85.0 | 14.7 | 0.3 | 9.8 | 11.3 | 9.9 | 0 | 0 |
| 1,000, node 1 slowed, again | 3 | 20.9 ± 0.0 | 60.9 ± 1.6 | 32.2 ± 1.2 | 6.8 ± 0.4 | 24.0 ± 1.1 | 27.7 ± 1.1 | 23.1 ± 0.6 | 32 ± 36 | 112 ± 61 |
| the same, queue only | 3 | 20.9 ± 0.0 | 58.9 ± 5.3 | 33.8 ± 4.2 | 7.3 ± 1.1 | 27.6 ± 3.2 | 30.5 ± 3.4 | 26.8 ± 2.7 | 62 ± 28 | 186 ± 157 |
| the same, CPU only | 3 | 20.9 ± 0.0 | 60.9 ± 4.5 | 32.2 ± 3.1 | 6.9 ± 1.4 | 24.2 ± 4.2 | 27.5 ± 4.2 | 21.7 ± 1.7 | 99 ± 302 | 6,434 ± 1,623 |

Rows "again", "queue only", "CPU only" are the score comparison below. Shares believed won against committed first:

| Users per PC | Runs | Node 1 won | Node 1 first | Node 2 won | Node 2 first | Node 3 won | Node 3 first |
|---|---|---|---|---|---|---|---|
| 100 | 3 | 33.1 ± 0.9 | 30.8 ± 8.9 | 32.2 ± 2.4 | 35.5 ± 4.8 | 34.6 ± 3.3 | 33.7 ± 5.3 |
| 1,000 | 3 | 33.9 ± 1.1 | 30.9 ± 3.5 | 31.8 ± 0.8 | 36.1 ± 2.7 | 34.3 ± 0.8 | 33.0 ± 6.2 |
| 5,000 | 3 | 35.4 ± 0.2 | 31.4 ± 2.1 | 29.1 ± 0.1 | 35.0 ± 0.4 | 35.5 ± 0.3 | 33.6 ± 2.1 |
| 1,000, node 1 slowed | 3 | 6.3 ± 0.4 | 3.9 ± 0.5 | 45.5 ± 0.2 | 49.6 ± 2.0 | 48.2 ± 0.3 | 46.5 ± 2.4 |
| 1,000, elected faults | 3 | 35.2 ± 3.8 | 33.1 ± 7.0 | 28.3 ± 8.3 | 32.4 ± 8.6 | 36.5 ± 12.0 | 34.5 ± 14.2 |
| 4,500, Phase 1's pool | 3 | 25.7 ± 1.3 | 24.2 ± 1.8 | 36.5 ± 1.5 | 49.2 ± 1.8 | 37.8 ± 0.5 | 26.7 ± 3.6 |
| 5,000, Phase 1's settings | 1 | 19.6 | 19.1 | 36.1 | 37.0 | 44.3 | 43.9 |
| 9,000, Phase 1's settings | 1 | 33.8 | 33.7 | 30.8 | 32.7 | 35.4 | 33.6 |
| 1,000, node 1 slowed, again | 3 | 6.2 ± 0.3 | 4.1 ± 0.1 | 45.0 ± 3.3 | 50.0 ± 2.4 | 48.8 ± 2.9 | 45.9 ± 2.5 |
| the same, queue only | 3 | 17.3 ± 0.5 | 8.3 ± 1.3 | 40.6 ± 0.7 | 48.5 ± 2.4 | 42.1 ± 0.3 | 43.2 ± 1.3 |
| the same, CPU only | 3 | 17.3 ± 0.2 | 8.9 ± 1.3 | 42.6 ± 1.8 | 50.4 ± 1.9 | 40.1 ± 1.7 | 40.7 ± 3.3 |

- Node 1 is no longer slower: its earlier `bid_sent.service_us` median of 8.5 ms at 100 users per PC and 6.7 ms at 1,000,
  against 2.7 ms on nodes 2 and 3 on the same processor, was its power profile (D531). In the reruns all three take about
  2.7 ms a plan below stress load and each believes it won about a third of the rounds at every load.
- Failed proposals a run at 1,000 users per PC: node 1 9,946, node 2 1,311, node 3 6,577 (149 offers, 315 claims, 171
  releases), matching the clients' offer and release timeouts (23.7 and 25.5 per 1,000) and claims queued (26.8).

## The election's score under imbalance (2026-12-04, D527, D531)

`ph2skew-1000` with only `score` changed, 3 runs each, interleaved with the ten cells, a round of every cell per run
number, 13:41 to 17:23. Latency on client PCs 1 and 3 (client PC 2's p99 at most 8% higher under every score). Node 1's
plans took 13.1 to 13.2 ms against 2.7 ms. The runs of 2026-12-03 evening (5 per score, node 1 on the balanced profile)
are in `analysis/out/powersave/`.

| Score | Runs | Node 1 won % | Node 1 first % | Node 2 first % | Node 3 first % | Split % | Planned twice % | Refused a run | Reports/s | p50 ms | p99 ms |
|---|---|---|---|---|---|---|---|---|---|---|---|
| expected wait | 3 | 6.2 ± 0.3 | 4.1 ± 0.1 | 50.0 ± 2.4 | 45.9 ± 2.5 | 24.0 ± 1.1 | 23.1 ± 0.6 | 0 ± 0 | 1,334 ± 8 | 93 ± 5 | 216 ± 30 |
| queue only | 3 | 17.3 ± 0.5 | 8.3 ± 1.3 | 48.5 ± 2.4 | 43.2 ± 1.3 | 27.6 ± 3.2 | 26.8 ± 2.7 | 92 ± 213 | 1,330 ± 14 | 93 ± 2 | 232 ± 21 |
| CPU only | 3 | 17.3 ± 0.2 | 8.9 ± 1.3 | 50.4 ± 1.9 | 40.7 ± 3.3 | 24.2 ± 4.2 | 21.7 ± 1.7 | 8,410 ± 1,583 | 1,294 ± 9 | 97 ± 6 | 1,711 ± 9 |

- 1,765,866 reports, all answered, 0 unaccounted; 8,009 checkpoints compared, 0 differing.
- CPU only: the refusals are node 1's (`plans_refused_node_1` 6,782 of 6,835 a run in the stream analysis).

## Parameter sweeps (D457, D531)

From `analysis/phase2_stream.py` over the 54 sweep runs of 2026-12-04 20:42 to 2026-12-05 01:49 (all six PCs on the
performance profile, a round of every cell per run number, `analysis/phase2_extra/perf-series2.sh`), `analysis/phase2_sweeps.py`
for the figures and these rows; node and load programs of main `3fa4013` on all six PCs. 1,000 users per client PC, 3 runs a
point, the chosen value in bold. Each sweep's baseline ran in the same session: `ph2fanout-3` for fan-out, hops, lease and
programs, `ph2outage-20000` for outage and tries. The peer link was healthy: peer p99 47 to 56 ms in every cell (the earlier
sweeps of 2026-12-02/03, 5 runs a point, had client PC 2's Wi-Fi link slow, 180 to 680 ms; they are in
`analysis/out/powersave/phase2-sweeps`). Measured time: 8,677,334 reports answered, 0 gave up, 0 expired; 48,002 checkpoints
and 173 claims digests compared, 0 mismatches. Whole-run request accounting (`phase2_requests.py`,
`analysis/out/perf/requests-sweeps.log`): 10,696,908 sent, 10,696,875 answered, 0 gave up, 33 still in an outbox at the
run's end (all in `ph2outage-45000`: 16, 13 and 4), 0 unaccounted.

### Gossip fan-out

| Fan-out | Zone reached (% of the zone's other programs) | Sends per update (copies sent) | Duplicates (per new delivery) | Age at delivery (ms, median) | Peer round trip (ms, p99) | Reports (ms, p99) | Runs |
|---|---|---|---|---|---|---|---|
| 1 | 18.3 ± 0.0 | 6.13 ± 0.00 | 0.16 ± 0.00 | 57.3 ± 1.4 | 55.2 ± 1.1 | 192 ± 21 | 3 |
| 2 | 45.8 ± 0.1 | 28.5 ± 0.1 | 1.14 ± 0.00 | 43.0 ± 2.5 | 55.3 ± 1.9 | 196 ± 14 | 3 |
| **3** | 47.5 ± 1.5 | 44.4 ± 1.4 | 1.75 ± 0.02 | 1,346 ± 13 | 55.9 ± 0.8 | 208 ± 14 | 3 |
| 5 | 28.0 ± 0.8 | 45.7 ± 1.1 | 2.35 ± 0.05 | 2,243 ± 18 | 55.9 ± 1.6 | 213 ± 23 | 3 |

### Gossip hop limit

| Hop limit | Zone reached (% of the zone's other programs) | Hops travelled (mean) | Sends per update (copies sent) | Duplicates (per new delivery) | Age at delivery (ms, median) | Reports (ms, p99) | Runs |
|---|---|---|---|---|---|---|---|
| 1 | 31.5 ± 0.1 | 0.68 ± 0.00 | 11.8 ± 0.0 | 0.29 ± 0.00 | 28.3 ± 3.8 | 182 ± 16 | 3 |
| 3 | 50.5 ± 0.1 | 1.39 ± 0.01 | 40.6 ± 0.2 | 1.77 ± 0.01 | 63.7 ± 14.1 | 212 ± 17 | 3 |
| **7** | 47.5 ± 1.5 | 1.93 ± 0.03 | 44.4 ± 1.4 | 1.75 ± 0.02 | 1,346 ± 13 | 208 ± 14 | 3 |
| 12 | 47.9 ± 2.1 | 1.98 ± 0.01 | 45.0 ± 1.9 | 1.76 ± 0.03 | 1,356 ± 9 | 201 ± 14 | 3 |

### Presence lease

| Lease | Renewals (a second, at the cloud) | All operations (a second, at the cloud) | Renewal latency (ms, p99) | Report latency (ms, p99) | Node CPU (cores, mean) | Node network (KB/s) | Runs |
|---|---|---|---|---|---|---|---|
| 5 | 1,996 ± 72 | 4,199 ± 86 | 134 ± 7 | 211 ± 5 | 1.57 ± 0.12 | 656 ± 21 | 3 |
| **10** | 963 ± 126 | 3,201 ± 190 | 133 ± 17 | 208 ± 14 | 1.52 ± 0.17 | 620 ± 55 | 3 |
| 20 | 416 ± 72 | 2,656 ± 100 | 127 ± 25 | 199 ± 33 | 1.71 ± 0.28 | 670 ± 108 | 3 |
| 40 | 215 ± 8 | 2,445 ± 83 | 130 ± 18 | 208 ± 6 | 1.47 ± 0.02 | 582 ± 11 | 3 |

### Programs per client PC

| Programs | Report latency (ms, p99) | Peer latency (ms, median) | Client PC CPU (% busy, p95) | Zone reached (% of the zone's other programs) | Peer sends (a second, all programs) | Whole zone reached (% of updates) | Runs |
|---|---|---|---|---|---|---|---|
| 5 | 190 ± 23 | 37.9 ± 0.5 | 7.40 ± 0.56 | 87.0 ± 0.4 | 106,641 ± 918 | 27.5 ± 1.2 | 3 |
| **10** | 208 ± 14 | 37.4 ± 0.4 | 11.3 ± 2.0 | 47.5 ± 1.5 | 118,322 ± 230 | 2.73 ± 1.00 | 3 |
| 20 | 197 ± 17 | 40.5 ± 0.0 | 16.0 ± 2.3 | 25.9 ± 1.5 | 130,778 ± 623 | 0.00 ± 0.00 | 3 |
| 40 | 195 ± 2 | 40.5 ± 0.0 | 17.7 ± 2.5 | 13.0 ± 0.1 | 133,982 ± 1,901 | 0 | 3 |

### Outage length

| Outage | Reconciliation (s, median) | Reports queued offline (a run) | Updates held for peers (thousands a run) | Claims to reconcile (a run) | Offline claims resent (a run) | Answered unknown (a run) | Runs |
|---|---|---|---|---|---|---|---|
| 5 | 3.07 ± 0.75 | 3,384 ± 1,379 | 2,339 ± 53 | 112 ± 76 | 273 ± 193 | 55.7 ± 90.2 | 3 |
| **20** | 13.2 ± 2.7 | 15,407 ± 1,925 | 2,363 ± 226 | 433 ± 529 | 1,294 ± 527 | 672 ± 298 | 3 |
| 45 | 41.4 ± 53.6 | 27,328 ± 7,650 | 2,160 ± 226 | 3.00 ± 8.61 | 2,637 ± 930 | 2,637 ± 927 | 3 |

### Tries per peer message

| Tries | Acknowledged (% of peer messages) | Sends (a second, all programs) | Failed (peer messages a run) | Updates held for peers (thousands a run) | Peer round trip (ms, p99) | Reports (ms, p99) | Runs |
|---|---|---|---|---|---|---|---|
| 1 | 96.3 ± 3.5 | 79,649 ± 27,410 | 362,986 ± 245,802 | 2,711 ± 249 | 55.8 ± 4.1 | 207 ± 18 | 3 |
| **3** | 97.5 ± 2.5 | 68,476 ± 28,584 | 201,736 ± 133,529 | 2,363 ± 226 | 55.3 ± 0.8 | 202 ± 29 | 3 |
| 5 | 98.2 ± 1.2 | 68,105 ± 19,934 | 139,814 ± 46,345 | 2,359 ± 496 | 55.5 ± 1.7 | 197 ± 42 | 3 |

Findings:

- **A zone's peer list is the same 16 programs everywhere.** `discover` returns at most 16 records, one per program first,
  in client-ID order (D321, D288, D357), so every program lists the 16 lowest-numbered programs of a zone: at 10 programs a
  PC, client PC 1's ten and 20000-20005; client PC 3's programs get almost no copies (one baseline run of the earlier sweeps:
  PC 1 sent 3.3 million copies to PC 2 and 31,521 to PC 3; not recounted on the reruns). Coverage follows 16 / (3 x programs - 1):
  25.9% at 20 programs (bound 27.1%), 13.0% at 40 (13.4%); at 5 programs (15 in all) 87.0%.
- **Fan-out 2 reaches nearly as much as 3 for far less**: 45.8% of the zone against 47.5%, 28.5 sends per update against
  44.4, 1.14 duplicates per new copy against 1.75, median age 43 ms against 1,346 ms. At 3 and 5 the 256 copies in flight
  (D362) are full: 2.1 and 6.0 million copies held a run, against 799 at 2; peer sends 77k/s at 2, 118k at 3, 121k at 5.
  The earlier sweeps' "2 beats 3" (47.2% against 34.7%) was the slow link's; it does not hold on the reruns.
- **Hop limit**: 3 reached 50.5%, 7 and 12 47.5% and 47.9%; 3 held almost no copies (1,139 a run) and its median age was
  64 ms against 1,346 ms; copies stop at about 2 hops.
- **Lease**: renewals ~ 3 x 3,000 / lease (1,996, 963, 416, 215 a second); no latency or CPU trend from 5 to 40 s, network
  within 15%.
- **Programs**: no latency trend; client PC CPU p95 7.4% at 5 programs to 17.7% at 40.
- **Outage**: reconciliation median 3.1, 13.2 and 41.4 s (45 s runs: 66.3, 27.8, 30.2 s). At 45 s nearly every offline
  claim found its offer ended (60 s offers, D441): 2,637 speculative, 2,637 unknown a run, 9 to reconciliation in all
  (1, 1, 7); 20% unknown at 5 s and 52% at 20 s. `workload_claim_no_offer` at 45 s: 103, 0, 103.
- **Tries**: 1 try fails 363k peer messages a run, 3 fail 202k, 5 fail 140k, all within the spread; the runs of one
  number had the same outages (16, 19, 18), and run by run 3 saved 44-45% of 1's failures and 5 a further 15-36%.

<!-- PENDING-RERUN (D531) -->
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

| | Phase 2 cells, 2026-12-04 | Earlier Phase 2 cells, 2026-11-29 | Stress and extra runs | Parameter sweeps | Phase 1 scenarios again |
|---|---|---|---|---|---|
| Runs | 42 | 50 | 57 | 54 (2026-12-04/05) | 15 |
| Simulated users, most at once | 15,000 | 15,000 | 39,000 | 3,000 | -- |
| Requests sent | 8,649,332 | 10,433,376 | 39,011,825 | 10,696,908 | 14,742,164 |
| Answered | 8,648,187 | 10,431,181 | 38,809,131 | 10,696,875 | 14,742,164 |
| Gave up after all retries | 1,145 | 2,195 | 202,694 | 0 | 0 |
| Still in an outbox when the run ended | 0 | 0 | 0 | 33 | -- |
| Unaccounted for | 0 | 0 | 0 | 0 | 0 |
| Phase 2 actions | 14,168,631 | 17,130,849 | -- | 17,477,172 | -- |
| Digest checkpoints compared | 36,067 | 43,632 | 43,659 | 48,002 | 8,514 |
| Digest mismatches | 0 | 0 | 0 | 0 | 0 |
| Directory digest mismatches | 0 | 0 | 2 (one node's copy in `ph2light-12000`, repaired) | 0 | -- |
| Claims digest mismatches | 0 | 0 | 2 (the same) | 0 | -- |

The 2026-12-04 column is the ten cells (30 runs), `ph2skew-1000` (3) and the three score cells (9); all 1,145 that gave
up were in `ph2users-5000`. The stress and extra column still holds the 5 runs of `ph2skew-1000` of 2026-12-01; with batch 2
it drops the 13 runs of `ph2fault-100`, `ph2fault-1750` and `ph2random-1000` of 2026-12-01 (3,015,965 sent, all answered,
11,490 checkpoints) and adds their 9 reruns (1,640,486 sent, all answered, `analysis/out/perf/requests-extra.log`; 6,277 checkpoints,
0 mismatches); all 202,694 that gave up were in the stress runs <!-- PENDING-RERUN (D531) --> (batch 3). The sweeps
column's 33 in an outbox were all in `ph2outage-45000` (`analysis/out/perf/requests-sweeps.log`). The earlier sweeps (90 runs of 2026-12-02/03: 17,369,170 sent, 17,369,140
answered, 30 in an outbox, 0 unaccounted, 28,137,561 actions, 81,140 checkpoints, 0 mismatches) are kept as the earlier record.
<!-- PENDING-RERUN (D531) --> every column but the first. The 3 December runs come on top: the afternoon's 9 (5,357,083 sent, 36,173 gave
up, all on client PC 2, 0 unaccounted, 8,812 checkpoints, 0 mismatches) and the evening's 15 of the score comparison
(2,837,454 sent, all answered, 0 unaccounted, 13,256 checkpoints, 0 mismatches), since run again. Before batch 2: 282 runs in all;
without the Phase 1 scenarios, 267 runs and 85,033,719 reports. With batch 2 and the earlier runs kept: 345 runs, 330
without the Phase 1 scenarios, and 97,371,113 reports sent in those 330, none unaccounted.

<!-- PENDING-RERUN (D531) -->
## Phase 1 scenarios on the Phase 2 build

The regress mode of the Phase 1 runner (D449), repeats 21 and 22, on the same build; `analysis/phase1/phase1_analyze.py runs/p2regress`. The comparison with Phase 1 is Table `tab:regression` in `09-results.tex`.
