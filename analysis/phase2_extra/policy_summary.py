"""The election's score under imbalance (D527): per run of ph2polwait, ph2polqueue and ph2polcpu, the nodes' shares of
the committed plans and the shares of rounds each believed it won (from analysis/out/phase2-races, phase2_races.py),
the reports answered a second, the median program's p50 and the slowest program's p99 on client PCs 1 and 3, with
client PC 2's apart (the programs' summaries, as the stress tables), the plans refused, and the split rounds. Prints per-run lines and, per score, the mean and a 95%
Student-t interval over the runs. Run from the repository root after phase2_races.py has read the runs."""
import glob
import json
import math
import re
import subprocess
import sys

sys.path.insert(0, "analysis")
import numpy as np  # noqa: E402
from scipy import stats  # noqa: E402

import phase2_stress_check  # noqa: E402

CELLS = (("ph2polwait", "expected wait"), ("ph2polqueue", "queue only"), ("ph2polcpu", "CPU only"))
KEYS = ("committed_share_node_1", "committed_share_node_2", "committed_share_node_3", "won_share_node_1",
        "split_share", "duplicate_per_committed", "rps", "p50", "p99", "p99_pc2", "refused", "gave_up")


def refused(run):
    n = 0
    for path in glob.glob(f"{run}/node-*.jsonl.gz"):
        out = subprocess.run(["zgrep", "-c", "-F", '"ev":"overloaded"', path], capture_output=True, text=True).stdout
        n += int(out.strip() or 0)
    return n


def p99_pc(run, pc):
    """The slowest program's p99 on one client PC, from its printed summary."""
    worst = 0.0
    for path in glob.glob(f"{run}/users-{pc}-*.out*"):
        with phase2_stress_check.opener(path) as f:
            for line in f:
                m = re.match(r"latency ms: mean [\d.]+, p50 [\d.]+, p95 [\d.]+, p99 ([\d.]+)", line)
                if m:
                    worst = max(worst, float(m[1]))
    return worst


def p99_pcs_1_3(run):
    """Client PC 2's route to the nodes goes over the Wi-Fi and was slow on the evening of 3 December, so the latency
    is read on client PCs 1 and 3, as in the stress-load failure (D522)."""
    return max(p99_pc(run, 1), p99_pc(run, 3))


def ci(values):
    v = np.array(values, float)
    if len(v) < 2:
        return v.mean(), float("nan")
    return v.mean(), stats.t.ppf(0.975, len(v) - 1) * v.std(ddof=1) / math.sqrt(len(v))


def main():
    for cell, label in CELLS:
        rows = []
        for run in sorted(glob.glob(f"runs/{cell}/1000/run-*")):
            name = f"{cell}-1000-{run.rsplit('/', 1)[1]}"
            try:
                r = json.load(open(f"analysis/out/phase2-races/{name}.json"))
            except OSError:
                continue
            s = phase2_stress_check.run_stats(run)
            r.update(rps=s["rps"], p50=s["p50_median"], p99=p99_pcs_1_3(run), p99_pc2=p99_pc(run, 2),
                     gave_up=s["gave_up"], refused=refused(run))
            rows.append(r)
            print(name, json.dumps({k: round(r[k], 4) for k in KEYS}))
        if rows:
            print(label, len(rows), {k: "%.4g ± %.2g" % ci([r[k] for r in rows]) for k in KEYS})


if __name__ == "__main__" and len(sys.argv) == 1:
    main()


def latex_rows():
    """The report's tab:policy rows: per score, mean $\\pm$ 95% interval over its runs."""
    def cell(values, scale=1.0, digits=1):
        m, h = ci([v * scale for v in values])
        return f"{m:,.{digits}f}" if h != h else f"{m:,.{digits}f} $\\pm$ {h:,.{digits}f}"
    for cell_name, label in CELLS:
        rows = []
        for run in sorted(glob.glob(f"runs/{cell_name}/1000/run-*")):
            name = f"{cell_name}-1000-{run.rsplit('/', 1)[1]}"
            try:
                r = json.load(open(f"analysis/out/phase2-races/{name}.json"))
            except OSError:
                continue
            s = phase2_stress_check.run_stats(run)
            r.update(rps=s["rps"], p50=s["p50_median"], p99=p99_pcs_1_3(run), refused=refused(run))
            rows.append(r)
        if not rows:
            continue
        print(" & ".join([
            label, str(len(rows)),
            cell([r["won_share_node_1"] for r in rows], 100), cell([r["committed_share_node_1"] for r in rows], 100),
            cell([r["committed_share_node_2"] for r in rows], 100), cell([r["committed_share_node_3"] for r in rows], 100),
            cell([r["split_share"] for r in rows], 100), cell([r["duplicate_per_committed"] for r in rows], 100),
            cell([r["refused"] for r in rows], 1, 0), cell([r["rps"] for r in rows], 1, 0),
            cell([r["p50"] for r in rows], 1, 0), cell([r["p99"] for r in rows], 1, 0),
        ]) + " \\\\")


if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "--latex":
    latex_rows()
