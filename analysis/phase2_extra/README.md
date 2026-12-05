# Phase 2: the one-off readers and lab drivers behind the report's later tables

Each script reads one run folder (`runs/<experiment>/<cell>/run-N`, gzipped logs) and prints what one table of the
Phase 2 report needs. They were written for 2 and 3 December 2026 and are kept so every table can be reproduced; the
analysis proper is `analysis/analyze.py` and the `phase2_*.py` scripts beside this folder, which have tests. Run each
from the repository root with `.venv/bin/python analysis/phase2_extra/<script> <run folder>`.

| Script | Report table | What it reads |
|---|---|---|
| `dir_window.py` | tab:hardlab | the directory's counters over the measured window, `directory_state`, `directory_write` |
| `dir_recount.py` | the 310 directory positions (D520) | directory and claims digests where two nodes logged the same position |
| `cp_count.py` | checkpoints in the stress-fault runs | `state_checkpoint` at equal log indexes |
| `p2p_by_pc.py` | tab:p2ppc | `p2p_sent` by sending and receiving client PC |
| `recon_episodes.py`, `recon_account.py` | tab:s8settle, tab:s7held | reconciliation entries replayed in log order |
| `tfault_read.py` | the 6,000-users row of tab:faultload (D522) | detection, recovery, p99 before, during and after |
| `bw_read.py` | tab:network (D521) | each PC's `/proc/net/dev` dumps, `bw-<pc>.log` |
| `session_facts.py` | tab:usecases (D523) | the session's node and page logs and its driver log |
| `p2_rows.py` | the Phase 2 rows a plan sent (section on the planner) | `phase2_assigned`, `commit_result` |
| `failover_tables.py` | tab:interrupted, tab:faultfaults (D529) | `analysis/out/phase2-failover/*.json` |
| `races_table.py` | tab:races, tab:wonshare (D528) | `analysis/out/phase2-races/*.json` |
| `perf-series.sh`, `perf-series2.sh` to `perf-series4.sh`, `spread-b1.sh`, `spread5000.sh` | the D531 reruns and their spread analysis | the six PCs, all on the performance profile |
| `cloudoff_read.py` | tab:cloudoff (D532), with `cloudoff-driver.sh` and its cell `ph2cloudoff-100.toml` | the nodes' `silenced`/`rejoined`, every program's peer, report and presence lines |
| `policy_summary.py` | tab:policy (D527), with `--latex` | the races JSON, the programs' summaries, `overloaded` |

The lab drivers ran the extra series on the six PCs: `bw-series.sh` (D521), `tfault.sh` (D522), `session.sh` and
`repeat.sh` (D523), `policy.sh` (D527). Each copies a temporary cell into `experiments/` and removes it after, because
`tests/experiment_cells.rs` counts the cells; the cell each used is in its design-log entry.
