#!/usr/bin/env bash
# The light-load cells again, with all six PCs on the performance power profile (4 December 2026).
# Node 1 had been on "balanced" in every earlier run and planned about 3x slower than nodes 2 and 3 below
# stress load. The earlier runs of these cells move to runs/old/<cell>-run-N-powersave, where the analysis
# does not see them; nothing is deleted. Three runs a cell, a round of every cell per run number, so each
# cell meets the same lab hours.
cd /home/cse1/distributedddd/DIstributedSYstems
CELLS="ph2users-100 ph2users-1000 ph2users-5000 ph2offline-0 ph2offline-10 ph2offline-30 ph2conflict-0ms ph2conflict-500ms ph2conflict-2000ms ph2fault-1000 ph2skew-1000 ph2polwait-1000 ph2polqueue-1000 ph2polcpu-1000"
REPS_WANTED=${REPS_WANTED:-3}
MIN_FREE_GB=10

profiles() {
  local h out=""
  for h in cse1@10.40.2.29 cse1@10.40.32.242 cse1@10.40.0.73 local cse1@10.40.1.240 cse1@10.7.57.129; do
    if [[ $h == local ]]; then out+=" pc1=$(cat /sys/devices/system/cpu/cpufreq/policy0/energy_performance_preference)"
    else out+=" ${h#cse1@}=$(ssh -o BatchMode=yes "$h" cat /sys/devices/system/cpu/cpufreq/policy0/energy_performance_preference)"; fi
  done
  echo "power:$out"
}

mkdir -p runs/old
for c in $CELLS; do
  e=${c%%-*}; r=${c#*-}
  for d in runs/$e/$r/run-*; do
    [[ -d $d ]] && mv "$d" "runs/old/$c-$(basename "$d")-powersave"
  done
done
echo "old runs moved to runs/old/*-powersave $(date +%T)"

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
rm -f experiments/ph2polwait-1000.toml experiments/ph2polqueue-1000.toml experiments/ph2polcpu-1000.toml
echo "perf series done $(date +%T)"
