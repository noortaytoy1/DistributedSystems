"""Plans that sent a Phase 2 row (an online volunteer or an offer unit), per run: distinct requests with a
`phase2_assigned` line over the `commit_result` lines that committed."""
import json,subprocess,sys,collections
for run in sys.argv[1:]:
    kinds={}; committed=0
    for n in (1,2,3):
        out=subprocess.run(['zgrep','-F','-e','"phase2_assigned"','-e','"commit_result"',f'{run}/node-{n}.jsonl.gz'],capture_output=True,text=True).stdout
        for l in out.splitlines():
            e=json.loads(l)
            if e['ev']=='phase2_assigned':
                r=(e['request']['client'],e['request']['seq']); kinds.setdefault(r,e['kind'])
            elif e.get('outcome')=='committed': committed+=1
    c=collections.Counter(kinds.values())
    print(run, 'committed',committed,'phase2',len(kinds),'%.1f%%'%(100*len(kinds)/committed), dict(c))
