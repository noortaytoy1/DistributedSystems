"""LaTeX rows for the report's tab:races and tab:wonshare (D528), from analysis/out/phase2-races/*.json (written by
analysis/phase2_races.py): per cell, the mean of its runs with a 95% Student-t interval. Run from the repository root."""
import glob
import json
import math

import numpy as np
from scipy import stats

CELLS = (
    ("ph2users-100", "100"), ("ph2users-1000", "1,000"), ("ph2users-5000", "5,000"),
    ("ph2skew-1000", "1,000, node 1 slowed"), ("ph2random-1000", "1,000, elected faults"),
    ("ph2pool-4500", "4,500, Phase~1's pool"), ("ph2tuned-5000", "5,000, Phase~1's settings"),
    ("ph2tuned-9000", "9,000, Phase~1's settings"),
    ("ph2polwait-1000", "1,000, node 1 slowed, again"), ("ph2polqueue-1000", "the same, queue only"),
    ("ph2polcpu-1000", "the same, CPU only"),
)


def runs_of(cell):
    return [json.load(open(f)) for f in sorted(glob.glob(f"analysis/out/phase2-races/{cell}-run-*.json"))]


def fmt(values, scale=1.0, digits=1):
    v = np.array(values, float) * scale
    if len(v) < 2:
        return f"{v.mean():,.{digits}f}"
    half = stats.t.ppf(0.975, len(v) - 1) * v.std(ddof=1) / math.sqrt(len(v))
    return f"{v.mean():,.{digits}f} $\\pm$ {half:,.{digits}f}"


def main():
    print("% tab:races")
    for cell, label in CELLS:
        rs = runs_of(cell)
        if not rs:
            continue
        print(" & ".join([
            label, str(len(rs)), fmt([r["window_mean_ms"] for r in rs]),
            fmt([r["bids_seen_3_share"] for r in rs], 100), fmt([r["bids_seen_2_share"] for r in rs], 100),
            fmt([r["bids_seen_1_share"] for r in rs], 100), fmt([r["split_share"] for r in rs], 100),
            fmt([r["winners_differ_share"] for r in rs], 100), fmt([r["duplicate_per_committed"] for r in rs], 100),
            fmt([r["takeovers_suspected"] for r in rs], 1, 0), fmt([r["takeovers_backstop"] for r in rs], 1, 0),
        ]) + " \\\\")
    print("% tab:wonshare")
    for cell, label in CELLS:
        rs = runs_of(cell)
        if not rs:
            continue
        cols = [label, str(len(rs))]
        for n in (1, 2, 3):
            cols += [fmt([r[f"won_share_node_{n}"] for r in rs], 100), fmt([r[f"committed_share_node_{n}"] for r in rs], 100)]
        print(" & ".join(cols) + " \\\\")
    print("% failed proposals a run, by kind and node")
    for cell, label in CELLS:
        rs = runs_of(cell)
        keys = sorted({k for r in rs for k in r if k.startswith("failed_")})
        print(cell, {k: round(sum(r.get(k, 0) for r in rs) / len(rs)) for k in keys})


if __name__ == "__main__":
    main()
