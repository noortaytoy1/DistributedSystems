"""Each PC's network use in a bandwidth run, from its once-a-second /proc/net/dev dumps: the mean over the measured
two minutes and the busiest second, received and sent, per interface that carried traffic."""
import sys, json, glob, os, gzip
run = sys.argv[1]
meta = json.load(open(f"{run}/run.json"))
# The measured window, on PC 1's clock: the first client program's start plus the warm-up.
starts = []
for f in glob.glob(f"{run}/client-1000*.jsonl.gz"):
    for line in gzip.open(f, "rt"):
        if '"client_started"' in line:
            starts.append(json.loads(line)["ts_us"] / 1e6); break
t0 = min(starts) + meta["warmup_s"]; t1 = t0 + meta["measured_s"]
def samples(path):
    out, t, cur = [], None, {}
    for line in open(path):
        if line.startswith("T "):
            if t is not None: out.append((t, cur))
            t, cur = float(line.split()[1]), {}
        elif ":" in line:
            name, rest = line.split(":", 1)
            v = rest.split()
            cur[name.strip()] = (int(v[0]), int(v[8]))
    if t is not None: out.append((t, cur))
    return out
rows = {}
for path in sorted(glob.glob(f"{run}/bw-*.log")):
    pc = os.path.basename(path)[3:-4]
    s = [x for x in samples(path) if t0 - 1 <= x[0] <= t1 + 1]
    res = {}
    for iface in s[0][1]:
        if iface in ("lo",) or iface.startswith(("docker", "br-", "tailscale")): continue
        rx = [(b[1][iface][0] - a[1][iface][0]) / (b[0] - a[0]) for a, b in zip(s, s[1:])]
        tx = [(b[1][iface][1] - a[1][iface][1]) / (b[0] - a[0]) for a, b in zip(s, s[1:])]
        span = s[-1][0] - s[0][0]
        mrx = (s[-1][1][iface][0] - s[0][1][iface][0]) / span; mtx = (s[-1][1][iface][1] - s[0][1][iface][1]) / span
        if mrx + mtx < 2000: continue
        res[iface] = dict(rx_MBps=round(mrx / 1e6, 2), tx_MBps=round(mtx / 1e6, 2), peak_rx_MBps=round(max(rx) / 1e6, 2), peak_tx_MBps=round(max(tx) / 1e6, 2),
                          mean_Mbps_total=round((mrx + mtx) * 8 / 1e6, 1), seconds=len(rx))
    rows[pc] = res
print(json.dumps({"run": run, "users": meta["users"], "window": [t0, t1], "pcs": rows}, indent=1))
