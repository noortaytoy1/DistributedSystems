#!/usr/bin/env python3
"""Each fault of a run, one row each (D529): who was silenced and for how long, whether the nodes elected it (the
tickets they drew), the requests it interrupted and who finished them, how long the others took to suspect it, how
many log entries it replayed on return, and whether it stayed out of the work until it was current.

    python3 analysis/phase2_failover.py <out-dir> <run-dir> [<run-dir> ...]

Interrupted requests: the silenced node had closed a bid round as the winner in the 5 s before it went silent, and
no node had replied to the request by then. The window and both events are on the silenced node's own clock; the
"no node had replied" check compares the nodes' clocks, which NTP keeps within a few milliseconds of each other.
For each such request the clients' `client_done` says which node answered (`from`) and whose plan it was
(`executor`), or `client_gave_up` says nobody did. Readiness: the silenced node's own `bid_sent`, `replied`,
`commit` and `takeover_started` between `restored` and `rejoined`, which should be none.

Writes one JSON per run to <out-dir>/<experiment>-<cell>-run-N.json: {"faults": [...], "totals": {...}}.
"""
import json
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path

LOOKBACK_US = 5_000_000
SUSPECT_WITHIN_US = 5_000_000
FAULT_EVENTS = ("fault_election", "silenced", "restored", "rejoin_started", "rejoined", "peer_suspected")
WORK_EVENTS = ("bid_round_closed", "replied", "commit", "bid_sent", "takeover_started")
GATED = ("bid_sent", "replied", "commit", "takeover_started")


def lines_of(path, names):
    grep = "zgrep" if str(path).endswith(".gz") else "grep"
    args = [grep, "-F"]
    for name in names:
        args += ["-e", f'"ev":"{name}"']
    proc = subprocess.Popen([*args, str(path)], stdout=subprocess.PIPE, text=True)
    for line in proc.stdout:
        try:
            yield json.loads(line)
        except json.JSONDecodeError:
            continue
    proc.wait()


def request_id(e):
    r = e.get("request")
    return (r["client"], r["seq"]) if r else None


def faults_of(node_fault_events):
    """`node_fault_events`: {node: [events]} with the fault events of each node, in its log order."""
    faults = []
    for node, events in sorted(node_fault_events.items()):
        election = None
        cur = None
        for e in events:
            ev = e["ev"]
            if ev == "fault_election" and e.get("victim") == node:
                election = e
            elif ev == "silenced":
                cur = {"node": node, "silenced_us": e["ts_us"], "ms": e.get("ms")}
                if election is not None and 0 <= e["ts_us"] - election["ts_us"] < 2_000_000:
                    cur["elected"] = True
                    cur["round"] = election.get("round")
                    cur["tickets"] = election.get("tickets")
                else:
                    cur["elected"] = False
                election = None
                faults.append(cur)
            elif cur is not None and ev == "restored":
                cur["restored_us"] = e["ts_us"]
            elif cur is not None and ev == "rejoin_started":
                cur["applied_before"] = e.get("applied")
            elif cur is not None and ev == "rejoined":
                cur["rejoined_us"] = e["ts_us"]
                cur["applied_after"] = e.get("applied")
                cur["target"] = e.get("leader_commit")
                cur["recovery_ms"] = e.get("recovery_us", 0) / 1000
                cur = None
    # Detection: each other node's first suspicion of the silenced node after it went silent.
    for f in faults:
        waits = []
        for node, events in node_fault_events.items():
            if node == f["node"]:
                continue
            for e in events:
                if (e["ev"] == "peer_suspected" and e.get("peer") == f["node"]
                        and 0 <= e["ts_us"] - f["silenced_us"] < SUSPECT_WITHIN_US):
                    waits.append(e["silent_ms"])
                    break
        f["detected_ms"] = sum(waits) / len(waits) if waits else None
        f["suspected_by"] = len(waits)
    return faults


def interrupted_of(faults, node_work_events):
    """`node_work_events`: {node: [events]}, the work events near the faults. Fills each fault's work-side fields
    and returns {request: fault index}."""
    replied_at = defaultdict(list)
    for events in node_work_events.values():
        for e in events:
            if e["ev"] == "replied":
                replied_at[request_id(e)].append(e["ts_us"])
    interrupted = {}
    for i, f in enumerate(faults):
        sil = f["silenced_us"]
        res = f.get("restored_us")
        rej = f.get("rejoined_us")
        won = set()
        gate = Counter()
        committed_by_victim = set()
        for e in node_work_events.get(f["node"], ()):
            t = e["ts_us"]
            ev = e["ev"]
            if sil - LOOKBACK_US <= t < sil:
                if ev == "bid_round_closed" and e.get("i_won"):
                    won.add(request_id(e))
                elif ev == "commit" and e.get("kind") == "commit_result" and e.get("outcome") == "committed":
                    committed_by_victim.add(request_id(e))
            if ev in GATED and res is not None and rej is not None and res <= t < rej:
                gate[ev] += 1
        ids = [r for r in won if not any(t < sil for t in replied_at.get(r, ()))]
        f["won_before"] = len(won)
        f["interrupted"] = len(ids)
        f["interrupted_planned_by_victim"] = sum(r in committed_by_victim for r in ids)
        f["served_before_current"] = sum(gate.values())
        f["replayed"] = (f.get("applied_after") or 0) - (f.get("applied_before") or 0)
        f["caught_up"] = (f.get("applied_after") is not None and f.get("target") is not None
                          and f["applied_after"] >= f["target"])
        for r in ids:
            interrupted[r] = i
    return interrupted


def outcomes_of(faults, interrupted, client_events):
    """`client_events` yields `client_done` and `client_gave_up` events. Fills each fault's client-side fields."""
    counts = defaultdict(Counter)
    for e in client_events:
        r = request_id(e)
        if r not in interrupted:
            continue
        i = interrupted[r]
        victim = faults[i]["node"]
        c = counts[i]
        if e["ev"] == "client_gave_up":
            c["gave_up"] += 1
            c["gave_up_pc_" + str(r[0] // 10000)] += 1
        elif e["ev"] == "client_done":
            c["answered"] += 1
            c["from_victim" if e.get("from") == victim else "from_others"] += 1
            c["victims_plan" if e.get("executor") == victim else "planned_again"] += 1
            c["resent"] += e.get("attempts", 1) > 1
    for i, f in enumerate(faults):
        c = counts[i]
        for key in ("answered", "from_victim", "from_others", "victims_plan", "planned_again", "resent", "gave_up"):
            f[key] = c[key]
        f["gave_up_by_pc"] = {k[-1]: v for k, v in c.items() if k.startswith("gave_up_pc_")}
        f["unseen"] = f["interrupted"] - f["answered"] - f["gave_up"]


def totals_of(faults):
    loaded = [f for f in faults if f.get("won_before", 0) > 0]
    keys = ("interrupted", "interrupted_planned_by_victim", "answered", "from_victim", "from_others",
            "victims_plan", "planned_again", "resent", "gave_up", "unseen", "served_before_current")
    out = {"faults": len(faults), "faults_under_load": len(loaded),
           "elected": sum(1 for f in faults if f.get("elected"))}
    for k in keys:
        out[k] = sum(f.get(k, 0) for f in faults)
    out["caught_up"] = sum(1 for f in faults if f.get("caught_up"))
    return out


def node_log(run, node):
    for path in [run / f"node-{node}.jsonl.gz", run / f"node-{node}.jsonl"]:
        if path.exists():
            return path
    return None


def analyse(run):
    fault_events = {n: list(lines_of(node_log(run, n), FAULT_EVENTS)) for n in (1, 2, 3) if node_log(run, n)}
    faults = faults_of(fault_events)
    # Kept: every node's work in the seconds before any silence, and the silenced node's own while it catches up.
    before = [(f["silenced_us"] - LOOKBACK_US - 1_000_000, f["silenced_us"]) for f in faults]
    work = {}
    for n in fault_events:
        catching_up = [(f.get("restored_us", 0), f.get("rejoined_us", 0)) for f in faults if f["node"] == n]
        work[n] = [e for e in lines_of(node_log(run, n), WORK_EVENTS)
                   if any(a <= e["ts_us"] < b for a, b in before) or any(a <= e["ts_us"] < b for a, b in catching_up)]
    interrupted = interrupted_of(faults, work)
    del work

    def clients():
        for path in sorted([*run.glob("client-*.jsonl.gz"), *run.glob("client-*.jsonl")]):
            yield from lines_of(path, ("client_done", "client_gave_up"))

    outcomes_of(faults, interrupted, clients())
    return {"faults": faults, "totals": totals_of(faults)}


def main():
    out_dir = Path(sys.argv[1])
    out_dir.mkdir(parents=True, exist_ok=True)
    for arg in sys.argv[2:]:
        run = Path(arg)
        name = f"{run.parent.parent.name}-{run.parent.name}-{run.name}"
        result = {"run": name, **analyse(run)}
        (out_dir / f"{name}.json").write_text(json.dumps(result, indent=1))
        t = result["totals"]
        print(f"{name}: {t['faults']} faults ({t['elected']} elected), {t['interrupted']} interrupted, "
              f"{t['from_others']} answered by others, {t['from_victim']} by the silent node, {t['gave_up']} gave up, "
              f"{t['served_before_current']} served before current", flush=True)


if __name__ == "__main__":
    main()
