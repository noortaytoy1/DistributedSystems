"""Count the operations a Phase 2 run's cloud answered, a second, from the few lines that say so (D455).

    python3 analysis/phase2_ops.py runs/ph2tuned/13000/run-1 [run ...]

`phase2_stream.py` gives `cloud_ops_per_s` for a run it can hold in memory (`analyze.operations_metrics`). A stress run
past its peak can be too big for one lab PC even with `P2_DROP`, so this gives the same figure from the programs' own
summaries (`users-*.out`: reports answered and each action's answers in the measured time) and the clients' presence
lines (`presence_registered`, `presence_renewed`, read through zgrep, counted from the measured start on), with the
same names. It reads no node line and holds no event, so any run fits.
"""

import argparse
import glob
import gzip
import json
import os
import re
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import analyze

ACTION = re.compile(r"([a-z_]+:[a-z_]+) (\d+)")


def opener(path):
    return gzip.open(path, "rt") if path.endswith(".gz") else open(path)


def summaries(run):
    """Each program's measured counts, summed: `count` and the `workload_*` names of `analyze.workload_metrics`."""
    totals = {"count": 0}
    for path in glob.glob(os.path.join(run, "users-*.out*")):
        with opener(path) as f:
            for line in f:
                done = re.match(r"client \d+: done (\d+),", line)
                if done:
                    totals["count"] += int(done[1])
                if line.startswith("phase2:"):
                    for key, n in ACTION.findall(line.split("actions", 1)[1]):
                        name = "workload_" + key.replace(":", "_")
                        totals[name] = totals.get(name, 0) + int(n)
    return totals


def presence_lines(path):
    """One client log's presence answers and its program's start line, picked out by grep."""
    cat = "zcat" if path.endswith(".gz") else "cat"
    out = subprocess.run(f"{cat} {path} | grep -F -e '\"ev\":\"presence_re' -e '\"ev\":\"client_started\"'",
                         shell=True, capture_output=True, text=True, check=False).stdout
    return out.splitlines()


def operations(run):
    meta = json.loads(Path(run, "run.json").read_text(encoding="utf-8"))
    logs = sorted(glob.glob(os.path.join(run, "client-*.jsonl*")))
    with ThreadPoolExecutor(8) as pool:
        per_log = list(pool.map(presence_lines, logs))
    starts = [json.loads(line)["ts_us"] for lines in per_log for line in lines if '"ev":"client_started"' in line]
    start = min(starts) + meta["warmup_s"] * 1_000_000
    metrics = summaries(run)
    metrics["presence_register_count"] = 0
    metrics["presence_renew_count"] = 0
    for lines in per_log:
        for line in lines:
            if '"ev":"client_started"' in line or json.loads(line)["ts_us"] < start:
                continue
            if '"ev":"presence_registered"' in line:
                metrics["presence_register_count"] += 1
            elif '"ev":"presence_renewed"' in line:
                metrics["presence_renew_count"] += 1
    return meta, analyze.operations_metrics(metrics, meta["measured_s"])


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("runs", nargs="+")
    args = parser.parse_args()
    for run in args.runs:
        meta, ops = operations(run)
        kinds = ", ".join(f"{k[len('cloud_ops_'):-len('_per_s')]} {v:,.0f}" for k, v in ops.items() if k != "cloud_ops_per_s")
        print(f"{meta['experiment']}-{meta['cell']}-run-{meta['run']}: {ops['cloud_ops_per_s']:,.0f} operations a second "
              f"({kinds})")
        print(json.dumps({"run": f"{meta['experiment']}-{meta['cell']}-run-{meta['run']}", **ops}))


if __name__ == "__main__":
    main()
