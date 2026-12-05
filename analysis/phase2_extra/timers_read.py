"""The detection and bid-window setting (D533): the 1,000-users cell at the cells' timers against Phase 1's, run by run.

For each run folder: the reports' latency on the client over the measured window (p50, p99), the reports given up,
the offers, releases and claims that got no answer (from each program's `workload_done`), and the times a node
began to suspect a peer (`peer_suspected`). The bid races come from analysis/phase2_races.py on the same runs.

  .venv/bin/python analysis/phase2_extra/timers_read.py runs/ph2users/1000/run-* runs/ph2timers/1000/run-*
"""
import glob
import gzip
import json
import subprocess
import sys


def grep(path, *names):
    args = ["zgrep" if path.endswith(".gz") else "grep", "-F"]
    for n in names:
        args += ["-e", f'"ev":"{n}"']
    out = subprocess.run([*args, path], capture_output=True, text=True).stdout
    for line in out.splitlines():
        try:
            yield json.loads(line)
        except json.JSONDecodeError:
            pass


def pct(xs, q):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(q * len(xs)))] if xs else float("nan")


for run in sys.argv[1:]:
    meta = json.load(open(f"{run}/run.json"))
    clients = sorted(glob.glob(f"{run}/client-*.jsonl.gz"))
    starts = [e["ts_us"] for f in clients[:3] for e in grep(f, "client_started")]
    t0 = min(starts) + meta["warmup_s"] * 1_000_000
    t1 = t0 + meta["measured_s"] * 1_000_000
    lat, gave, calls = [], 0, {}
    for f in clients:
        for e in grep(f, "client_done", "client_gave_up", "workload_done"):
            if e["ev"] == "client_done" and t0 <= e["ts_us"] < t1:
                lat.append(e["latency_us"] / 1000)
            elif e["ev"] == "client_gave_up":
                gave += 1
            elif e["ev"] == "workload_done":
                for k, v in e["actions"].items():
                    if k.split(":")[0] in ("offer", "release", "claim"):
                        calls[k] = calls.get(k, 0) + v
    suspected = sum(1 for f in glob.glob(f"{run}/node-*.jsonl*") for _ in grep(f, "peer_suspected"))
    def per_k(kind, bad):
        total = sum(v for k, v in calls.items() if k.startswith(kind + ":"))
        return 1000 * sum(calls.get(f"{kind}:{b}", 0) for b in bad) / total if total else float("nan")
    print(json.dumps({
        "run": run, "answered_per_s": round(len(lat) / meta["measured_s"], 1),
        "p50_ms": round(pct(lat, 0.5), 1), "p99_ms": round(pct(lat, 0.99), 1), "gave_up": gave,
        "offers_timeout_per_k": round(per_k("offer", ["timeout"]), 2),
        "releases_timeout_per_k": round(per_k("release", ["timeout"]), 2),
        "claims_queued_per_k": round(per_k("claim", ["queued"]), 2),
        "peer_suspected": suspected,
    }))
