"""State checkpoints compared between nodes at the same log index in one run, and how many differed."""
import sys,glob,json,subprocess
from collections import defaultdict
d=sys.argv[1]; at=defaultdict(dict)
for f in glob.glob(f"{d}/node-*.jsonl.gz"):
    for l in subprocess.run(["zgrep","-F",'"ev":"state_checkpoint"',f],capture_output=True,text=True).stdout.splitlines():
        try: e=json.loads(l)
        except json.JSONDecodeError: continue
        at[e["log_index"]][e["src"]]=e["digest"]
sh=[v for v in at.values() if len(v)>1]
print(d, len(sh), sum(1 for v in sh if len(set(v.values()))>1))
