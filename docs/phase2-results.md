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

## Scenario 7: held updates and offline claims

| Outage chance/min | Updates held | Delivered later | Dropped too old | limit | obsolete | refused | Claims queued | Reconciling on return |
|---|---|---|---|---|---|---|---|---|
| 0% | 2,172,585 ± 11,587 | 95,978 ± 4,978 | 0 | 2,115,081 ± 11,172 | 51 ± 10 | 0 | 304.0 ± 84.4 | 0.0 |
| 10% | 2,337,786 ± 99,592 | 75,059 ± 16,379 | 0 | 2,294,484 ± 102,122 | 113 ± 37 | 0 | 585.4 ± 209.5 | 182.0 ± 145.8 |
| 30% | 2,382,454 ± 80,932 | 65,748 ± 9,391 | 0 | 2,342,495 ± 86,992 | 201 ± 31 | 0 | 1,288.8 ± 334.3 | 477.6 ± 182.0 |

## Scenario 8: claims and conflicts

| Claim delay ms | Claims/s | Granted | Refused online per 1,000 | Reconciling per 1,000 | Claim p50 ms | p99 ms | Claims mismatches |
|---|---|---|---|---|---|---|---|
| 0 | 77.7 | 5,646 ± 528 | 394.0 | 0.0 | 32.8 ± 0.7 | 142.5 ± 10.3 | 0 |
| 500 | 73.2 | 5,642 ± 653 | 348.6 | 0.0 | 32.8 ± 0.5 | 139.0 ± 12.0 | 0 |
| 2,000 | 61.0 | 4,902 ± 305 | 299.1 | 0.0 | 32.6 ± 0.9 | 139.8 ± 10.2 | 0 |

## Scenario 8: who settled each conflict

| Cell | Entries opened | Settled by a release | Resolved by the owner | Open at the end |
|---|---|---|---|---|
| Outages 10% | 171.6 ± 122.0 | 27.6 ± 12.5 | 0.0 | 89.2 ± 51.5 |
| Outages 30% | 457.6 ± 157.0 | 75.6 ± 29.8 | 0.0 | 241.6 ± 72.4 |
| Delay 0 ms | 0.0 | 0.0 | 0.0 | 0.0 |
| Delay 500 ms | 0.0 | 0.0 | 0.0 | 0.0 |
| Delay 2,000 ms | 0.0 | 0.0 | 0.0 | 0.0 |

## Scenario 9: throughput and latency

| Users per PC | Users in all | Reports answered/s | Gave up | p50 ms | p95 ms | p99 ms | Phase 2 actions/s |
|---|---|---|---|---|---|---|---|
| 100 | 300 | 134 ± 1 | 0.0 | 91 ± 1 | 124 ± 3 | 166 ± 9 | 279 ± 1 |
| 1,000 | 3,000 | 1,333 ± 2 | 0.0 | 95 ± 1 | 152 ± 4 | 210 ± 5 | 2,651 ± 28 |
| 5,000 | 15,000 | 3,149 ± 31 | 379.4 ± 40.1 | 1,739 ± 1 | 7,395 ± 97 | 14,928 ± 440 | 7,193 ± 272 |

## Scenario 9: resources

| Users per PC | Node cores | Node queue mean | Node memory MB | Node network MB/s | Node queue highest | Client PC CPU busy p95 | Client PC memory free lowest MB |
|---|---|---|---|---|---|---|---|
| 100 | 0.3 ± 0.0 | 0 | 35 ± 0 | 0.3 ± 0.0 | 0 | 0.05 ± 0.01 | 11,959 ± 92 |
| 1,000 | 1.8 ± 0.0 | 1 ± 0 | 193 ± 0 | 0.6 ± 0.0 | 17 ± 9 | 0.26 ± 0.01 | 11,856 ± 194 |
| 5,000 | 4.6 ± 0.4 | 49 ± 4 | 488 ± 8 | 1.3 ± 0.1 | 64 ± 1 | 0.30 ± 0.01 | 11,514 ± 101 |


## Totals

| | Phase 2 cells | Phase 1 scenarios again |
|---|---|---|
| Runs | 50 | 15 |
| Simulated users, most at once | 15,000 | -- |
| Requests sent | 10,433,376 | 14,742,164 |
| Answered | 10,431,181 | 14,742,164 |
| Gave up after all retries | 2,195 | 0 |
| Unaccounted for | 0 | 0 |
| Phase 2 actions | 17,130,849 | -- |
| Digest checkpoints compared | 43,632 | 8,514 |
| Digest mismatches | 0 | 0 |
| Directory digest mismatches | 0 | -- |
| Claims digest mismatches | 0 | -- |

## Phase 1 scenarios on the Phase 2 build

The regress mode of the Phase 1 runner (D449), repeats 21 and 22, on the same build; `analysis/phase1/phase1_analyze.py runs/p2regress`. The comparison with Phase 1 is Table `tab:regression` in `09-results.tex`.
