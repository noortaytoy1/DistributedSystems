"""The directory's counters over a run's measured window, from the node that logged the most directory_state lines:
expired, superseded and revived at the window's end minus its start; records and live at the end; plus the presence
writes by outcome in the window, from every node's directory_write lines (each write is logged by its proposer)."""
import sys, json, glob, gzip, subprocess
from collections import Counter
d = sys.argv[1]
meta = json.load(open(f"{d}/run.json"))
st = []
for f in glob.glob(f"{d}/client-*.jsonl.gz"):
    for l in gzip.open(f, "rt"):
        if '"client_started"' in l: st.append(json.loads(l)["ts_us"]); break
t0 = min(st) + meta["warmup_s"] * 1e6; t1 = t0 + meta["measured_s"] * 1e6
best = []
writes = Counter()
for f in glob.glob(f"{d}/node-*.jsonl.gz"):
    out = subprocess.run(["zgrep", "-E", '"ev":"(directory_state|directory_write)"', f], capture_output=True, text=True).stdout
    states = []
    for l in out.splitlines():
        try: e = json.loads(l)
        except json.JSONDecodeError: continue
        if e["ev"] == "directory_state": states.append(e)
        elif t0 <= e["ts_us"] < t1: writes[e.get("kind", "?") + ":" + e.get("outcome", "?")] += 1
    if len(states) > len(best): best = states
at = lambda t: max((e for e in best if e["ts_us"] <= t), key=lambda e: e["ts_us"])
a, b = at(t0), at(t1)
print(json.dumps({"run": d, **{k: b[k] - a[k] for k in ("expired", "superseded", "revived")}, "records_end": b["records"], "live_end": b["live"], "writes": dict(writes)}))
