"""Replay reconciliation entries in log order: a claim that opens an entry while its claimant already has one on
that offer replaces it; a release grant ends one. Also the programs' own count of Reconciling answers."""
import gzip, json, sys, glob
def key(r, u): return (r["provider"], r["seq"], u["client"], u["user"])
def run(d):
    ev = {}
    for f in glob.glob(f"{d}/node-*.jsonl.gz"):
        for line in gzip.open(f, "rt"):
            if '"reconciliation_opened"' in line or '"reconciliation_resolved"' in line:
                e = json.loads(line)
                if e["ev"] == "claim_conflict":
                    ev[("o", e["log_index"])] = (e["log_index"], 0, key(e["resource"], e["claimant"]))
                else:
                    ev[("r", e["log_index"], key(e["resource"], e["challenger"]))] = (e["log_index"], 1, key(e["resource"], e["challenger"]), e.get("by"))
            elif '"claims_state"' in line:
                e = json.loads(line)
                if e["last_applied"] >= ev.get("last", (0, 0))[0]: ev["last"] = (e["last_applied"], e["reconciling"])
    last = ev.pop("last")
    openset, episodes, replaced, granted, owner = set(), 0, 0, 0, 0
    for item in sorted(ev.values()):
        if item[1] == 0:
            if item[2] in openset: replaced += 1
            else: episodes += 1; openset.add(item[2])
        else:
            if item[3] == "release": granted += 1
            else: owner += 1
            openset.discard(item[2])
    prog = 0
    for f in glob.glob(f"{d}/client-*.jsonl.gz"):
        for line in gzip.open(f, "rt"):
            if '"claims_flushed"' in line: prog += json.loads(line)["reconciling"]
    return dict(opened=episodes + replaced, replaced=replaced, entries=episodes, granted=granted, owner=owner,
                open_replay=len(openset), open_state=last[1], programs_reconciling=prog)
for d in sys.argv[1:]:
    print(d.split("runs/")[1], json.dumps(run(d)))
