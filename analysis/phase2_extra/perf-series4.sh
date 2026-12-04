#!/usr/bin/env bash
# Fourth batch of D531: everything else that ran with a PC below full performance: the Phase 1 scenarios on the
# Phase 2 build (D449), the network runs (D521), the repeated use cases and the end-to-end session (D523).
cd /home/cse1/distributedddd/DIstributedSYstems
S=/tmp/claude-1004/-home-cse1-distributedddd/35102ee3-1c1d-43df-b539-7f3cc0b743f3/scratchpad
export REMOTE_DIR=distributedddd/DIstributedSYstems
until grep -q 'perf series 3 done\|STOP' runs/perf-series3.out 2>/dev/null; do sleep 30; done
echo "fourth batch starts $(date +%T)"
cp $S/cells4/*.toml experiments/
for e in ph2bw ph2repeat ph2session; do [[ -d runs/$e ]] && mv runs/$e runs/old/$e-powersave; done
[[ -d runs/p2regress ]] && mv runs/p2regress runs/old/p2regress-powersave
rsync -a --remove-source-files runs/old/ cse1@10.7.57.129:rescuemesh-archive/pc1-runs-old/ && find runs/old -mindepth 1 -type d -empty -delete && echo "old runs archived $(date +%T)"
gz() { find "$1" -name '*.jsonl' -print0 | xargs -0 -r -P 16 -n 2 gzip -6; }
echo "== Phase 1 scenarios $(date +%T)"
LAB_TEST_AUTO=1 LAB_OUT=runs/p2regress HOSTS=experiments/hosts-ph2 bash scripts/phase1/run-experiments.sh regress "21 22" 2>&1 | tail -5
echo "== network runs $(date +%T)"
bash analysis/phase2_extra/bw-series.sh 2>&1 | tail -12
echo "== repeated use cases $(date +%T)"
bash analysis/phase2_extra/repeat.sh runs/repeat-driver.log > runs/repeat-driver.out 2>&1 &
WARMUP=30 MEASURED=330 REPS=1 GAP=0 scripts/run-experiments.sh experiments/hosts-ph2 full ph2repeat-1000 2>&1 | tail -4
wait; gz runs/ph2repeat/1000/run-1
echo "== end-to-end session $(date +%T)"
bash analysis/phase2_extra/session.sh runs/session-driver.log > runs/session-driver.out 2>&1 &
WARMUP=30 MEASURED=600 REPS=1 GAP=0 scripts/run-experiments.sh experiments/hosts-ph2 full ph2session-100 2>&1 | tail -4
wait; gz runs/ph2session/100/run-1
rm -f experiments/ph2bw-*.toml experiments/ph2repeat-1000.toml experiments/ph2session-100.toml
echo "perf series 4 done $(date +%T)"
