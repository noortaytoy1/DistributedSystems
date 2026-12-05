#!/usr/bin/env bash
# Second batch of D531: the sweeps and the rest of phase2-extra.list, all six PCs on the performance profile.
# Starts when the first batch ends. Client PC 1 lacks the room for both, so the old runs under runs/old/ go to
# client PC 3 first (rsync removes each file here only once it is there), between batches, while the network is quiet.
cd /home/cse1/distributedddd/DIstributedSYstems
CELLS="$(tr '\n' ' ' < experiments/phase2-sweeps.list) ph2fault-100 ph2fault-1750 ph2random-1000"
REPS_WANTED=${REPS_WANTED:-3}
MIN_FREE_GB=10
ARCHIVE_HOST=cse1@10.7.57.129
ARCHIVE_DIR=rescuemesh-archive/pc1-runs-old

until grep -q 'perf series done\|STOP' runs/perf-series.out 2>/dev/null; do sleep 30; done
if grep -q STOP runs/perf-series.out; then echo "first batch stopped early: $(grep STOP runs/perf-series.out)"; exit 1; fi
echo "first batch done; starting the second $(date +%T)"

profiles() {
  local h out=""
  for h in cse1@10.40.2.29 cse1@10.40.32.242 cse1@10.40.0.73 local cse1@10.40.1.240 cse1@10.7.57.129; do
    if [[ $h == local ]]; then out+=" pc1=$(cat /sys/devices/system/cpu/cpufreq/policy0/energy_performance_preference)"
    else out+=" ${h#cse1@}=$(ssh -o BatchMode=yes "$h" cat /sys/devices/system/cpu/cpufreq/policy0/energy_performance_preference)"; fi
  done
  echo "power:$out"
}

for c in $CELLS; do
  e=${c%%-*}; r=${c#*-}
  for d in runs/$e/$r/run-*; do
    [[ -d $d ]] && mv "$d" "runs/old/$c-$(basename "$d")-powersave"
  done
done
echo "old runs of the second batch moved to runs/old $(date +%T); runs/old holds $(du -sh runs/old | cut -f1)"

ssh -o BatchMode=yes "$ARCHIVE_HOST" "mkdir -p $ARCHIVE_DIR" || { echo "STOP: cannot reach client PC 3 for the archive"; exit 1; }
if rsync -a --remove-source-files runs/old/ "$ARCHIVE_HOST:$ARCHIVE_DIR/"; then
  find runs/old -mindepth 1 -type d -empty -delete
  echo "archived on client PC 3 ($ARCHIVE_DIR): $(ssh -o BatchMode=yes "$ARCHIVE_HOST" "du -sh $ARCHIVE_DIR | cut -f1"); left here: $(find runs/old -type f | wc -l) files; $(df -h / | tail -1 | awk '{print $4}') free $(date +%T)"
else
  echo "STOP: rsync to client PC 3 failed; nothing removed that was not copied"; exit 1
fi

# Wait for the first batch's analysis: it runs on this PC, which is also client PC 1, so not during a run.
until [[ -e runs/b1-analysed.flag && -e runs/lab-free.flag ]]; do sleep 30; done   # lab-free: no practice demo on the PCs
echo "first batch analysed; second batch runs from $(date +%T)"

for rep in $(seq 1 "$REPS_WANTED"); do
  profiles
  for c in $CELLS; do
    free=$(df --output=avail -BG / | tail -1 | tr -dc 0-9)
    if (( free < MIN_FREE_GB )); then echo "STOP: only ${free} GB free before $c run $rep"; exit 1; fi
    echo "== $c run $rep $(date +%T)"
    FIRST_REP=$rep REPS=$rep GAP=0 REMOTE_DIR=distributedddd/DIstributedSYstems \
      scripts/run-experiments.sh experiments/hosts-ph2 full "$c" 2>&1 | tail -4
    e=${c%%-*}; r=${c#*-}
    find "runs/$e/$r/run-$rep" -name '*.jsonl' -print0 | xargs -0 -r -P 16 -n 2 gzip -6
    echo "   $(du -sh "runs/$e/$r/run-$rep" | cut -f1); $(df -h / | tail -1 | awk '{print $4}') free"
  done
done
echo "perf series 2 done $(date +%T)"
