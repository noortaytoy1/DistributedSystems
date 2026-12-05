"""Facts of the end-to-end session from its node and page logs: who won the bids around the skew and the
silence, detection and recovery of the silenced node, the page's staged conflicts, and the digests."""
import gzip, json, glob, sys, re
from collections import Counter, defaultdict
run = sys.argv[1]; drv = sys.argv[2]
def lines(f):
    op = gzip.open if f.endswith(".gz") else open
    for l in op(f, "rt"):
        try: yield json.loads(l)
        except json.JSONDecodeError: pass
# Driver times, wall clock of PC 1, as ts_us.
import datetime
marks = {}
day = None
for l in open(drv):
    m = re.match(r"\[(\d\d:\d\d:\d\d\.\d+)\] (.*)", l)
    if not m: continue
    t, what = m.groups()
    marks.setdefault(what, t)
def us(t):
    d = datetime.datetime.strptime(__import__("os").environ.get("SESSION_DAY", "2026-12-03") + " " + t, "%Y-%m-%d %H:%M:%S.%f")
    return int(d.timestamp() * 1e6)
skew_on = us(marks["ctl skew --node 2 --work 5000"]); skew_off = us(marks["ctl skew --node 2 --work 1000"])
sil = us(marks["ctl silence --node 3 --ms 20000"])
nodes = {}
for f in sorted(glob.glob(f"{run}/node-*.jsonl.gz")):
    nodes[int(re.search(r"node-(\d+)", f).group(1))] = list(lines(f))
def wins(a, b):
    c = Counter()
    for n, es in nodes.items():
        c[n] = sum(1 for e in es if e["ev"] == "bid_round_closed" and e.get("i_won") and a <= e["ts_us"] < b)
    tot = sum(c.values()) or 1
    return {n: f"{c[n]} ({100*c[n]/tot:.1f}%)" for n in sorted(c)}
print("wins 60 s before skew", wins(skew_on - 60_000_000, skew_on))
print("wins during skew", wins(skew_on, skew_off))
print("wins 20 s after skew", wins(skew_off, skew_off + 20_000_000))
print("wins during silence of 3", wins(sil, sil + 20_000_000))
print("wins 60 s after silence", wins(sil + 25_000_000, sil + 85_000_000))
for n, es in nodes.items():
    for e in es:
        if e["ev"] in ("silenced", "rejoined", "restarted"): print("node", n, e["ev"], {k: v for k, v in e.items() if k not in ("src",)})
        if e["ev"] == "peer_suspected" and e.get("peer") == 3 and sil <= e["ts_us"] <= sil + 3_000_000:
            print("node", n, "suspected 3 after", (e["ts_us"] - sil) / 1000, "ms (driver clock vs node clock), silent_ms", e["silent_ms"])
        if e["ev"] == "peer_suspected" and e.get("peer") == 2 and e["ts_us"] > sil + 25_000_000:
            print("node", n, "suspected 2", e)
        if e["ev"] in ("claim_conflict", "reconciliation_resolved", "claim_write") and (
            e.get("claimant", e.get("challenger", {})).get("client") == 11 or e.get("resource", {}).get("provider") == 11):
            print("node", n, json.dumps(e))
# digests at equal log index
for ev, key in (("state_checkpoint", "log_index"), ("directory_state", "last_applied"), ("claims_state", "last_applied")):
    at = defaultdict(dict)
    for n, es in nodes.items():
        for e in es:
            if e["ev"] == ev: at[e[key]][n] = e["digest"]
    shared = {i: d for i, d in at.items() if len(d) > 1}
    print(ev, "compared at", len(shared), "log positions, mismatches", sum(1 for d in shared.values() if len(set(d.values())) > 1))
