"""Failover at stress load, with the definitions of analyze.fault_metrics: detection = mean peer_suspected.silent_ms
over the nodes' logs, recovery = mean rejoined.recovery_us, and the p99 and reports answered a second of the measured
reports sent before the silence, during it (silenced to restored), and after it. Reads only the lines it needs."""
import sys, json, glob, gzip, subprocess
import numpy as np
run = sys.argv[1]
meta = json.load(open(f"{run}/run.json"))
def grep(path, pat):
    out = subprocess.run(["zgrep", "-E", pat, path], capture_output=True, text=True).stdout
    for l in out.splitlines():
        try: yield json.loads(l)
        except json.JSONDecodeError: pass
nodes = sorted(glob.glob(f"{run}/node-*.jsonl.gz"))
ne = [e for f in nodes for e in grep(f, '"ev":"(peer_suspected|rejoined|silenced|restored|state_checkpoint|degraded_entered)"')]
sil = min(e["ts_us"] for e in ne if e["ev"] == "silenced"); res = max(e["ts_us"] for e in ne if e["ev"] == "restored")
det = [e["silent_ms"] for e in ne if e["ev"] == "peer_suspected"]
det_fault = [e["silent_ms"] for e in ne if e["ev"] == "peer_suspected" and sil <= e["ts_us"] <= sil + 3e6]
rec = [e["recovery_us"] / 1000 for e in ne if e["ev"] == "rejoined"]
cp = {}
for e in ne:
    if e["ev"] == "state_checkpoint": cp.setdefault(e["log_index"], set()).add(e["digest"])
done, gave = [], 0
for f in glob.glob(f"{run}/client-*.jsonl.gz"):
    es = list(grep(f, '"ev":"(client_started|client_done|client_gave_up)"'))
    st = [e["ts_us"] for e in es if e["ev"] == "client_started"]
    if not st: continue
    m = st[0] + meta["warmup_s"] * 1e6
    done += [(e["ts_us"] - e["latency_us"], e["latency_us"]) for e in es if e["ev"] == "client_done" and e["ts_us"] - e["latency_us"] >= m]
    gave += sum(1 for e in es if e["ev"] == "client_gave_up")
sent = [s for s, _ in done]
edges = {"before": (min(sent), sil), "during": (sil, res), "after": (res, max(sent))}
out = {"run": run, "silenced_s": round((res - sil) / 1e6, 1), "detection_mean_ms": round(float(np.mean(det)), 1),
       "detection_of_the_fault_ms": det_fault, "recovery_ms": [round(x) for x in rec], "gave_up": gave,
       "checkpoints_compared": sum(1 for d in cp.values()), "checkpoint_mismatches": sum(1 for d in cp.values() if len(d) > 1),
       "degraded_entered": sum(1 for e in ne if e["ev"] == "degraded_entered")}
for ph, (lo, hi) in edges.items():
    lat = [l for s, l in done if lo <= s < hi]
    out[ph] = {"p50_ms": round(float(np.percentile(lat, 50)) / 1000), "p99_ms": round(float(np.percentile(lat, 99)) / 1000), "reports_per_s": round(len(lat) / ((hi - lo) / 1e6))}
print(json.dumps(out))
