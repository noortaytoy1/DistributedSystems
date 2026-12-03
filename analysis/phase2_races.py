#!/usr/bin/env python3
"""Races in the bidding election, per run, from the nodes' logs (D528): how many bids each node saw when its round
closed, how often more than one node believed it won, how often the nodes named different winners, how often a
report was planned twice (a second commit answered `duplicate`, harmless since the first commit wins) and why
takeovers started, and which proposals failed to commit by their deadline, by kind. Over the whole run, warm-up included, so no clock but each node's own is read.

    python3 analysis/phase2_races.py <out-dir> <run-dir> [<run-dir> ...]

Reads only the `bid_round_closed`, `commit` and `takeover_started` lines, picked out by grep, and writes one JSON
per run to <out-dir>/<experiment>-<cell>-run-N.json.
"""
import json
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path

EVENTS = ("bid_round_closed", "commit", "takeover_started", "propose_failed")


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


def races(node_events):
    """`node_events` yields (node, event) pairs. Returns the run's counts and shares."""
    winners = defaultdict(set)
    believed = defaultdict(set)
    seen = Counter()
    won = Counter()
    committed = Counter()
    duplicates = Counter()
    takeovers = Counter()
    failed = Counter()
    windows = []
    for node, e in node_events:
        ev = e["ev"]
        if ev == "bid_round_closed":
            key = (e["request"]["client"], e["request"]["seq"], e["attempt"])
            winners[key].add(e["winner"])
            seen[e["bids_seen"]] += 1
            windows.append(e.get("window_us", 0))
            if e["i_won"]:
                believed[key].add(node)
                won[node] += 1
        elif ev == "commit" and e.get("kind") == "commit_result":
            if e.get("outcome") == "committed":
                committed[node] += 1
            elif e.get("outcome") == "duplicate":
                duplicates[node] += 1
        elif ev == "takeover_started":
            takeovers[e.get("reason", "other")] += 1
        elif ev == "propose_failed":
            failed[(node, e.get("kind") or "other")] += 1
    rounds = len(winners)
    closings = sum(seen.values())
    split = sum(1 for nodes in believed.values() if len(nodes) > 1)
    differ = sum(1 for names in winners.values() if len(names) > 1)
    none_won = sum(1 for key in winners if key not in believed)
    total_committed = sum(committed.values())
    total_won = sum(won.values())
    out = {
        "rounds": rounds,
        "closings": closings,
        "bids_seen_3_share": seen[3] / closings if closings else 0.0,
        "bids_seen_2_share": seen[2] / closings if closings else 0.0,
        "bids_seen_1_share": seen[1] / closings if closings else 0.0,
        "split_rounds": split,
        "split_share": split / rounds if rounds else 0.0,
        "winners_differ_share": differ / rounds if rounds else 0.0,
        "no_winner_rounds": none_won,
        "committed": total_committed,
        "duplicates": sum(duplicates.values()),
        "duplicate_per_committed": sum(duplicates.values()) / total_committed if total_committed else 0.0,
        "takeovers_suspected": takeovers["suspected"],
        "takeovers_backstop": takeovers["backstop"],
        "takeovers_other": sum(v for k, v in takeovers.items() if k not in ("suspected", "backstop")),
        "window_mean_ms": sum(windows) / len(windows) / 1000 if windows else 0.0,
    }
    for (node, kind), n in sorted(failed.items()):
        out[f"failed_{kind}"] = out.get(f"failed_{kind}", 0) + n
        out[f"failed_node_{node}"] = out.get(f"failed_node_{node}", 0) + n
    for node in (1, 2, 3):
        out[f"won_share_node_{node}"] = won[node] / total_won if total_won else 0.0
        out[f"committed_share_node_{node}"] = committed[node] / total_committed if total_committed else 0.0
    return out


def run_events(run):
    for node in (1, 2, 3):
        for path in [run / f"node-{node}.jsonl.gz", run / f"node-{node}.jsonl"]:
            if path.exists():
                for e in lines_of(path, EVENTS):
                    yield node, e
                break


def main():
    out_dir = Path(sys.argv[1])
    out_dir.mkdir(parents=True, exist_ok=True)
    for arg in sys.argv[2:]:
        run = Path(arg)
        name = f"{run.parent.parent.name}-{run.parent.name}-{run.name}"
        result = {"run": name, **races(run_events(run))}
        (out_dir / f"{name}.json").write_text(json.dumps(result, indent=1))
        print(f"{name}: split {result['split_share']:.1%}, all bids seen {result['bids_seen_3_share']:.1%}, "
              f"planned twice {result['duplicate_per_committed']:.1%}", flush=True)


if __name__ == "__main__":
    main()
