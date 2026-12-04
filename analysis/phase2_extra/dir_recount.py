"""Directory and claims digests compared where two or more nodes logged the same log position, per run."""
import sys, json, glob, subprocess
from collections import defaultdict
def run(d):
    res = {}
    for ev in ("directory_state", "claims_state"):
        at = defaultdict(dict)
        for f in glob.glob(f"{d}/node-*.jsonl.gz"):
            out = subprocess.run(["zgrep", "-F", f'"ev":"{ev}"', f], capture_output=True, text=True).stdout
            for l in out.splitlines():
                try: e = json.loads(l)
                except json.JSONDecodeError: continue
                at[e["last_applied"]][e["src"]] = e["digest"]
        shared = [v for v in at.values() if len(v) > 1]
        res[ev] = (len(at), len(shared), sum(1 for v in shared if len(set(v.values())) > 1))
    return res
print(json.dumps({sys.argv[1]: run(sys.argv[1])}))
