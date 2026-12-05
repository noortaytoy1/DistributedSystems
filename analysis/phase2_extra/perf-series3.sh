#!/usr/bin/env bash
# Third batch of D531: the stress series again (experiments/phase2-stress.list and the stress-load failure of D522),
# all six PCs on the performance profile, each cell with the number of runs it had before. Starts when the second batch
# ends; the old runs go to client PC 3 first, as in the second batch.
cd /home/cse1/distributedddd/DIstributedSYstems
S=/tmp/claude-1004/-home-cse1-distributedddd/35102ee3-1c1d-43df-b539-7f3cc0b743f3/scratchpad
ARCHIVE_HOST=cse1@10.7.57.129
ARCHIVE_DIR=rescuemesh-archive/pc1-runs-old
MIN_FREE_GB=20
until grep -q 'perf series 2 done\|STOP' runs/perf-series2.out 2>/dev/null; do sleep 30; done
grep -q STOP runs/perf-series2.out && echo "second batch stopped early: $(grep STOP runs/perf-series2.out); third goes on"
echo "third batch starts $(date +%T)"
cp $S/ph2tfault-6000.toml experiments/ph2tfault-6000.toml
CELLS="$(tr '\n' ' ' < experiments/phase2-stress.list) ph2tfault-6000"
declare -A N
for c in $CELLS; do e=${c%%-*}; r=${c#*-}; N[$c]=$(ls -d runs/$e/$r/run-* 2>/dev/null | wc -l); [[ ${N[$c]} -lt 1 ]] && N[$c]=1; done
for c in $CELLS; do e=${c%%-*}; r=${c#*-}; for d in runs/$e/$r/run-*; do [[ -d $d ]] && mv "$d" "runs/old/$c-$(basename "$d")-powersave"; done; done
if rsync -a --remove-source-files runs/old/ "$ARCHIVE_HOST:$ARCHIVE_DIR/"; then
  find runs/old -mindepth 1 -type d -empty -delete
  echo "stress runs archived on client PC 3; $(df -h / | tail -1 | awk '{print $4}') free $(date +%T)"
else echo "STOP: rsync to client PC 3 failed"; exit 1; fi
power() { local h o=""; for h in cse1@10.40.2.29 cse1@10.40.32.242 cse1@10.40.0.73 cse1@10.40.1.240 cse1@10.7.57.129; do o+=" ${h#cse1@}=$(ssh -o BatchMode=yes $h cat /sys/devices/system/cpu/cpufreq/policy0/energy_performance_preference)"; done; echo "power: pc1=$(cat /sys/devices/system/cpu/cpufreq/policy0/energy_performance_preference)$o"; }
power
for c in $CELLS; do
  e=${c%%-*}; r=${c#*-}
  for rep in $(seq 1 "${N[$c]}"); do
    free=$(df --output=avail -BG / | tail -1 | tr -dc 0-9)
    (( free < MIN_FREE_GB )) && { echo "STOP: only ${free} GB free before $c run $rep"; exit 1; }
    echo "== $c run $rep of ${N[$c]} $(date +%T)"
    FIRST_REP=$rep REPS=$rep GAP=0 REMOTE_DIR=distributedddd/DIstributedSYstems scripts/run-experiments.sh experiments/hosts-ph2 full "$c" 2>&1 | tail -4
    find "runs/$e/$r/run-$rep" -name '*.jsonl' -print0 | xargs -0 -r -P 16 -n 2 gzip -6
    echo "   $(du -sh "runs/$e/$r/run-$rep" | cut -f1); $(df -h / | tail -1 | awk '{print $4}') free"
  done
done
rm -f experiments/ph2tfault-6000.toml
echo "perf series 3 done $(date +%T)"
