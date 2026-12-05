"""Peer-to-peer round trips of one run by sending and receiving client PC: p50, p99 and resent share."""
import gzip, re, sys, glob
from multiprocessing import Pool
PC = {"10.7.57.193": 1, "10.7.16.246": 2, "10.40.1.240": 2, "10.7.57.140": 2, "10.7.57.129": 3}
pat = re.compile(rb'"to_addr":"([0-9.]+):\d+","ack":"(\w+)","tries":(\d+),"latency_us":(\d+)')
def one(path):
    src = int(path.split("client-")[1][0])
    out = {}
    op = gzip.open if path.endswith(".gz") else open
    with op(path, "rb") as f:
        for line in f:
            if b'"p2p_sent"' not in line: continue
            m = pat.search(line)
            if not m: continue
            dst = PC.get(m.group(1).decode(), 0)
            d = out.setdefault((src, dst), [[], 0, 0])
            if m.group(2) in (b"accepted", b"duplicate"): d[0].append(int(m.group(4)))
            d[1] += 1; d[2] += int(m.group(3)) > 1
    return out
if __name__ == "__main__":
    files = sorted(glob.glob(sys.argv[1] + "/client-*.jsonl*"))
    total = {}
    with Pool(12) as p:
        for out in p.imap_unordered(one, files):
            for k, (lat, n, r) in out.items():
                t = total.setdefault(k, [[], 0, 0]); t[0].extend(lat); t[1] += n; t[2] += r
    for k in sorted(total):
        lat, n, r = total[k]; lat.sort()
        q = lambda x: lat[min(len(lat) - 1, int(x * len(lat)))] / 1000 if lat else float("nan")
        print(f"PC {k[0]} -> PC {k[1]}: sends {n:>9,}  p50 {q(.5):6.1f} ms  p99 {q(.99):7.1f} ms  resent {100*r/max(n,1):5.2f}%")
