"""The cloud-off check (D532): with every node silenced at once, what still works between the users.

Reads one run folder: the nodes' `silenced`/`rejoined` lines give the outage; every client program's log gives, per
period, the peer updates sent and acknowledged, the peer updates taken in, the reports sent and answered, and the
presence renewals and registrations; the nodes' own UDP counters give the cloud's client traffic. The late program
(client 19000, started during the outage) is followed to see whether its users ever reach the directory.

  .venv/bin/python analysis/phase2_extra/cloudoff_read.py runs/ph2cloudoff/100/run-1
"""
import glob
import gzip
import json
import sys
from collections import Counter, defaultdict

run = sys.argv[1]
LATE = 19000


def lines(path):
    with gzip.open(path, "rt") if path.endswith(".gz") else open(path) as f:
        for line in f:
            try:
                yield json.loads(line)
            except json.JSONDecodeError:
                pass


def files(pattern):
    return sorted(glob.glob(f"{run}/{pattern}.jsonl.gz") + glob.glob(f"{run}/{pattern}.jsonl"))


# The outage on the nodes' own clocks: the first silence to the last return.
off, back = [], []
node_udp = defaultdict(list)
dir_writes_late = Counter()
for path in files("node-*"):
    for e in lines(path):
        ev = e["ev"]
        if ev == "silenced":
            off.append(e["ts_us"])
        elif ev == "rejoined":
            back.append(e["ts_us"])
        elif ev == "udp_counters":
            node_udp[e["src"]].append((e["ts_us"], e["rx_requests"], e["rx_datagrams"]))
        elif ev == "directory_write" and e.get("user", {}).get("client") == LATE:
            dir_writes_late[(e["kind"], e["outcome"])] += 1
t_off, t_back = min(off), max(back)
silence_end = t_off + 20_000_000
periods = [
    ("40 s before", t_off - 40_000_000, t_off),
    ("cloud off, 20 s", t_off, silence_end),
    ("first 20 s back", silence_end, silence_end + 20_000_000),
    ("20 to 40 s back", silence_end + 20_000_000, silence_end + 40_000_000),
]


def period(ts):
    for name, a, b in periods:
        if a <= ts < b:
            return name
    return None


counts = {name: Counter() for name, _, _ in periods}
late = Counter()
late_users = set()
for path in files("client-*"):
    for e in lines(path):
        ev, ts = e["ev"], e["ts_us"]
        src = int(e["src"].split("-")[1])
        if src == LATE:
            if ev.startswith("presence_") or ev in ("client_done", "p2p_sent", "p2p_received", "discovered"):
                late[ev] += 1
            if ev == "presence_registered":
                late_users.add(e["user"]["user"])
            if ev == "workload_done":
                late.update({f"done {k}": v for k, v in e["actions"].items() if k.startswith(("register", "discover", "peer_send", "report"))})
        p = period(ts)
        if p is None:
            continue
        c = counts[p]
        if ev == "p2p_sent":
            c[f"peer sent, {e['ack']}"] += 1
        elif ev == "p2p_received":
            c[f"peer taken in, {e['outcome']}"] += 1
        elif ev in ("client_sent", "client_done", "client_gave_up", "presence_renewed", "presence_registered",
                    "presence_lost", "peer_update_held", "peer_update_forwarded", "peer_update_dropped",
                    "gossip_published", "gossip_received", "discovered"):
            c[ev] += 1

# The cloud's client traffic: requests the three nodes read off their client port, per second, by period.
for name, a, b in periods:
    total = 0
    for src, xs in node_udp.items():
        inside = [x for x in xs if a <= x[0] < b]
        if len(inside) >= 2:
            total += inside[-1][1] - inside[0][1]
    counts[name]["cloud client requests read (3 nodes)"] = total

print(f"outage: silenced {len(off)} nodes; back {(t_back - t_off) / 1e6:.1f} s after the first silence")
keys = sorted({k for c in counts.values() for k in c})
width = max(len(k) for k in keys)
print(" " * width, *[f"{n:>18}" for n, _, _ in periods])
for k in keys:
    row = []
    for name, a, b in periods:
        row.append(f"{counts[name][k] / ((b - a) / 1e6):>14.1f} /s")
    print(f"{k:<{width}}", *row)
print("late program 19000:", dict(late), "users registered:", len(late_users))
print("nodes' directory writes for client 19000:", dict(dir_writes_late))
