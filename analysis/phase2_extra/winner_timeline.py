"""Scenario 1 over time: which node wins the bid rounds, 10 s at a time, as the offered load steps up and down.

Reads one run of the Phase 1 scenarios' load-step cell (runs/p2regress/e1/steps/run-N): the clients' `client_sent`
lines give the offered rate; each node's `bid_round_closed` lines with `i_won` give the rounds it won, and its
`bid_sent` lines its bid (expected wait) and its measured time per plan. The node logs are slim (a sample of the
per-request lines), so the shares are of the rounds in the sample, the same sample on every node.

  .venv/bin/python analysis/phase2_extra/winner_timeline.py runs/p2regress/e1/steps/run-21 docs/report/phase2/figures
"""
import glob
import gzip
import json
import statistics
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import analyze  # noqa: E402

run, out = sys.argv[1], Path(sys.argv[2])
BIN = 10_000_000


def lines(path):
    with gzip.open(path, "rt") as f:
        for line in f:
            yield line


sent = defaultdict(int)
t0 = None
for path in glob.glob(f"{run}/client-*.jsonl.gz"):
    for line in lines(path):
        if '"client_sent"' in line and '"attempt":0' in line:
            ts = json.loads(line)["ts_us"]
            sent[ts // BIN] += 1
start = min(sent)
won = defaultdict(lambda: defaultdict(int))
score = defaultdict(lambda: defaultdict(list))
for path in sorted(glob.glob(f"{run}/node-*.jsonl*.gz")):
    for line in lines(path):
        if '"bid_round_closed"' in line and '"i_won":true' in line:
            e = json.loads(line)
            won[e["ts_us"] // BIN][int(e["src"].split("-")[1])] += 1
        elif '"bid_sent"' in line:
            e = json.loads(line)
            score[e["ts_us"] // BIN][int(e["src"].split("-")[1])].append(e["score"])
bins = [b for b in sorted(sent) if sum(won[b].values()) >= 50 and sent[b] > 50 * 10]
x = [(b - start) * 10 for b in bins]

import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

fig, axes = plt.subplots(3, 1, figsize=(7.4, 6.4), sharex=True)
axes[0].plot(x, [sent[b] / 10 for b in bins], color="#5b6b7a", lw=2)
axes[0].set_ylabel("reports offered / s", fontsize=8)
for n in (1, 2, 3):
    axes[1].plot(x, [100 * won[b][n] / max(1, sum(won[b].values())) for b in bins], lw=2, label=f"node {n}",
                 color=analyze.SERIES[n - 1])
    axes[2].plot(x, [statistics.median(score[b][n]) / 1000 if score[b][n] else float("nan") for b in bins], lw=2,
                 color=analyze.SERIES[n - 1])
axes[1].axhline(100 / 3, color="#999999", lw=1, ls="--")
axes[1].set_ylabel("% of rounds won", fontsize=8)
axes[1].set_ylim(0, 70)
axes[1].legend(frameon=False, fontsize=8, ncol=3, loc="upper right")
axes[2].set_ylabel("median bid, ms", fontsize=8)
axes[2].set_xlabel("seconds into the run", fontsize=8)
for ax in axes:
    ax.grid(alpha=0.25)
    ax.tick_params(labelsize=8)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
fig.tight_layout()
fig.savefig(out / "ph2_winner_timeline.png", dpi=170)
rows = [(xx, sent[b] / 10, [round(100 * won[b][n] / max(1, sum(won[b].values())), 1) for n in (1, 2, 3)],
         [round(statistics.median(score[b][n]) / 1000, 2) if score[b][n] else None for n in (1, 2, 3)])
        for xx, b in zip(x, bins)]
for r in rows:
    print(*r)
