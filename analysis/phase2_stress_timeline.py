"""Draw a stress run over time, in 10-second steps: reports answered, their latency, resends and the nodes' suspicions (D455).

    .venv/bin/python analysis/phase2_stress_timeline.py runs/ph2stress/hold1750/run-1 runs/ph2pool/hold4500/run-1 \
        --out analysis/out/phase2/ph2stress_holds.png

The stress sweeps judge a step from the programs' totals. This shows whether a long run that fell did so steadily, as a
system that cannot keep up does, or in patches, as a network that slows for a while does. Only the client lines it needs
are read (`client_started`, `client_sent`, `client_done`), through zcat and grep, so a 5-minute run at 6,000 reports a
second fits in little memory. Clocks: each answer's time is its own program's clock, and the nodes' suspicions are the
nodes' clocks, which NTP keeps within a few milliseconds of each other in the lab; a 10-second step does not see that.
"""

import argparse
import json
import re
import subprocess
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

import analyze

STEP_S = 10
# How the figure names each stress sweep (D455).
SWEEP_NAMES = {"ph2stress": "Cells' pool", "ph2pool": "Phase 1's pool", "ph2tuned": "Phase 1's settings",
               "ph2light": "No planning work"}
TS = re.compile(r'"ts_us":(\d+)')
LATENCY = re.compile(r'"latency_us":(\d+)')
ATTEMPT = re.compile(r'"attempt":(\d+)')
SUSPECTED = re.compile(r"^(\S+Z)\s+INFO\s+\S*heartbeat: peer suspected")


def client_lines(path):
    """The lines of one client log the timeline reads, as (event, ts_us, value)."""
    cat = "zcat" if path.suffix == ".gz" else "cat"
    grep = subprocess.run(f"{cat} {path} | grep -F -e '\"ev\":\"client_done\"' -e '\"ev\":\"client_sent\"' "
                          f"-e '\"ev\":\"client_started\"'", shell=True, capture_output=True, text=True, check=False)
    rows = []
    for line in grep.stdout.splitlines():
        ts = int(TS.search(line)[1])
        if '"ev":"client_done"' in line:
            rows.append(("done", ts, int(LATENCY.search(line)[1])))
        elif '"ev":"client_sent"' in line:
            rows.append(("sent", ts, int(ATTEMPT.search(line)[1])))
        else:
            rows.append(("started", ts, 0))
    return rows


def suspicions(run):
    """When any node began to suspect a peer, in unix microseconds, from the nodes' own text logs."""
    times = []
    for path in sorted(run.glob("node-*.out")):
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
            match = SUSPECTED.match(line)
            if match:
                at = datetime.strptime(match[1], "%Y-%m-%dT%H:%M:%S.%fZ").replace(tzinfo=timezone.utc)
                times.append(int(at.timestamp() * 1_000_000))
    return times


def timeline(rows, suspected, warmup_s, measured_s):
    """Per 10-second step of the measured time: answered a second, p50 and p99 latency in ms, resends a second and
    suspicions. The measured time starts at the first program's start plus the warm-up, as analyze.measured_start."""
    starts = [ts for kind, ts, _ in rows if kind == "started"]
    start = min(starts) + warmup_s * 1_000_000
    steps = measured_s // STEP_S
    latencies = [[] for _ in range(steps)]
    resends = [0] * steps
    marks = [0] * steps

    def step_of(ts):
        index = (ts - start) // (STEP_S * 1_000_000)
        return index if 0 <= index < steps else None

    for kind, ts, value in rows:
        index = step_of(ts)
        if index is None:
            continue
        if kind == "done":
            latencies[index].append(value)
        elif kind == "sent" and value > 0:
            resends[index] += 1
    for ts in suspected:
        index = step_of(ts)
        if index is not None:
            marks[index] += 1
    out = []
    for index in range(steps):
        values = sorted(latencies[index])
        out.append({
            "t_s": (index + 1) * STEP_S,
            "answered_per_s": len(values) / STEP_S,
            "p50_ms": analyze.nearest_rank(values, 50) / 1000,
            "p99_ms": analyze.nearest_rank(values, 99) / 1000,
            "resends_per_s": resends[index] / STEP_S,
            "suspicions": marks[index],
        })
    return out


def run_timeline(run):
    meta = json.loads((run / "run.json").read_text(encoding="utf-8"))
    logs = sorted(p for p in [*run.glob("client-*.jsonl"), *run.glob("client-*.jsonl.gz")])
    with ThreadPoolExecutor(8) as pool:
        rows = [row for rows in pool.map(client_lines, logs) for row in rows]
    return meta, timeline(rows, suspicions(run), meta["warmup_s"], meta["measured_s"])


def plot(runs, out):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    rows = (("Reports answered", "per second", [("answered_per_s", "answered")]),
            ("Report latency", "ms", [("p50_ms", "p50"), ("p99_ms", "p99")]),
            ("Resends, and the nodes' suspicions", "per second / per 10 s",
             [("resends_per_s", "resends a second"), ("suspicions", "peers suspected in 10 s")]))
    fig, axes = plt.subplots(len(rows), len(runs), figsize=(4.6 * len(runs), 2.4 * len(rows)), squeeze=False)
    for column, (meta, steps) in enumerate(runs):
        pcs = max(meta.get("client_programs_expected", 30) // meta.get("programs_per_pc", 10), 1)
        name = f"{SWEEP_NAMES.get(meta['experiment'], meta['experiment'])}: {meta['users'] // pcs:,} users x {pcs} PCs"
        for row, (title, unit, series) in enumerate(rows):
            ax = axes[row][column]
            for color, (metric, label) in zip(analyze.SERIES, series):
                ax.plot([s["t_s"] for s in steps], [s[metric] for s in steps], color=color, linewidth=2, label=label)
            ax.set_ylim(bottom=0)
            analyze.style(ax, f"{name}\n{title}" if row == 0 else title, "seconds into the measured time", unit)
            if len(series) > 1:
                ax.legend(frameon=False, fontsize=8, loc="upper left")
    fig.tight_layout()
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=160)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("runs", type=Path, nargs="+")
    parser.add_argument("--out", type=Path, default=Path("analysis/out/phase2/ph2stress_holds.png"))
    args = parser.parse_args()
    runs = [run_timeline(run) for run in args.runs]
    for meta, steps in runs:
        print(f"{meta['experiment']}-{meta['cell']}:")
        for s in steps:
            print(f"  {s['t_s']:4d} s  {s['answered_per_s']:7.0f}/s  p50 {s['p50_ms']:6.0f}  p99 {s['p99_ms']:6.0f} ms"
                  f"  resends {s['resends_per_s']:5.1f}/s  suspicions {s['suspicions']}")
    plot(runs, args.out)
    args.out.with_suffix(".json").write_text(json.dumps(runs), encoding="utf-8")
    print(f"wrote {args.out}")


if __name__ == "__main__":
    main()
