"""Account for every reconciliation entry in a run: opened, re-opened by the same claimant, granted by a release,
still open. Node logs only, deduplicated by log index (each write is logged by its proposer)."""
import gzip, json, sys, glob, os
from collections import Counter
def run(d):
    meta = json.load(open(f"{d}/run.json"))
    first = None
    opens, rel, last_state = {}, {}, {}
    for f in sorted(glob.glob(f"{d}/node-*.jsonl.gz")):
        for line in gzip.open(f, "rt"):
            if '"claim_conflict"' not in line and '"reconciliation_resolved"' not in line and '"claims_state"' not in line:
                if first is None and '"ts_us"' in line:
                    first = json.loads(line)["ts_us"]
                continue
            e = json.loads(line)
            if first is None: first = e["ts_us"]
            if e["ev"] == "claim_conflict" and e["kind"] == "reconciliation_opened":
                opens[e["log_index"]] = e
            elif e["ev"] == "reconciliation_resolved":
                rel[(e["log_index"], e["challenger"]["client"], e["challenger"]["user"])] = e
            elif e["ev"] == "claims_state":
                if e["src"] not in last_state or e["last_applied"] >= last_state[e["src"]]["last_applied"]:
                    last_state[e["src"]] = e
    starts = []
    for f in glob.glob(f"{d}/client-*.jsonl.gz"):
        for line in gzip.open(f, "rt"):
            if '"client_started"' in line:
                starts.append(json.loads(line)["ts_us"]); break
    start = min(starts) + meta["warmup_s"] * 1_000_000
    pairs = Counter((json.dumps(e["resource"], sort_keys=True), json.dumps(e["claimant"], sort_keys=True)) for e in opens.values())
    inwin = [e for e in opens.values() if e["ts_us"] >= start]
    pairs_win = Counter((json.dumps(e["resource"], sort_keys=True), json.dumps(e["claimant"], sort_keys=True)) for e in inwin)
    top = max(last_state.values(), key=lambda e: e["last_applied"])
    by = Counter(e.get("by") for e in rel.values())
    by_win = Counter(e.get("by") for e in rel.values() if e["ts_us"] >= start)
    reopen_win = len(inwin) - len(pairs_win)
    return dict(opened_all=len(opens), opened_win=len(inwin), distinct_all=len(pairs), distinct_win=len(pairs_win),
                released_all=by["release"], released_win=by_win["release"], owner=by["owner"],
                reopen_win=reopen_win, open_end=top["reconciling"], auto_granted=top.get("auto_granted"), resolved=top.get("resolved"))
for d in sys.argv[1:]:
    print(d.split("runs/")[1], run(d))
