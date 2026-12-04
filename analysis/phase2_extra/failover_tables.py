"""LaTeX rows for the report's tab:interrupted and tab:faultfaults, from analysis/out/phase2-failover/*.json
(written by analysis/phase2_failover.py). Run from the repository root."""
import json,glob,collections
F='analysis/out/phase2-failover'
def n(x): return f"{x:,}"
cells=[('ph2fault-100','100, node 1 silenced 20 s'),('ph2fault-1000','1,000, node 1 silenced 20 s'),('ph2fault-1750','1,750, node 1 silenced 20 s'),('ph2random-1000','1,000, elected faults'),('ph2tfault-6000',"6,000, Phase~1's settings, node 1 silenced 20 s")]
print('% per cell')
for cell,label in cells:
    fs=sorted(glob.glob(f'{F}/{cell}-run-*.json'))
    T=collections.Counter(); faults=[]
    for f in fs:
        d=json.load(open(f)); T.update(d['totals']); faults+=d['faults']
    det=[f['detected_ms'] for f in faults if f.get('detected_ms') is not None]
    rep=[f['replayed'] for f in faults if f.get('applied_after') is not None]
    gpc=collections.Counter()
    for f in faults: gpc.update(f['gave_up_by_pc'])
    print(f"{label} & {len(fs)} & {T['faults']} & {T['elected']} & {n(T['interrupted'])} & {n(T['from_others'])} & {T['from_victim']} & {n(T['victims_plan'])} & {n(T['planned_again'])} & {n(T['resent'])} & {T['gave_up']} & {n(min(rep))} to {n(max(rep))} & {T['served_before_current']} \\\\  % detected first {sum(det)/len(det):.0f} ms; caught_up {T['caught_up']}/{T['faults']}; gave_up_by_pc {dict(gpc)}; under load {T['faults_under_load']}")
print('% per elected fault')
for r,f in [(int(f.split('-run-')[1][:-5]),f) for f in sorted(glob.glob(f'{F}/ph2random-1000-run-*.json'))]:
    d=json.load(open(f))
    for f in sorted(d['faults'], key=lambda f: f['silenced_us']):
        t=f.get('tickets') or {}
        tk='/'.join(n(t[k]) for k in ('1','2','3')) if t else '--'
        det=f"{f['detected_ms']:.0f}" if f.get('detected_ms') is not None else '--'
        rec=f"{f['recovery_ms']:.0f}" if f.get('recovery_ms') else '--'
        rep=n(f['replayed']) if f.get('applied_after') is not None else '--'
        print(f"{r} & {f.get('round','--')} & {f['node']} & {f['ms']/1000:.1f} & {det} & {f['interrupted']} & {f['from_others']} & {f['resent']} & {f['gave_up']} & {rep} & {rec} & {f['served_before_current']} \\\\")
