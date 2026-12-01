#!/usr/bin/env bash
# The Phase 2 stress sweeps (D455): raise the users per client PC until the system falls, with the whole Phase 2
# lifecycle on. Each step is `ph2users-1000` with only `users_per_pc` changed.
#
#   REMOTE_DIR=... scripts/phase2-stress.sh experiments/hosts [step ...]
#
#   STRESS=ph2stress (default)  the Phase 2 cells' own planner pool, as E1: 4 threads a node, 64 jobs waiting
#   STRESS=ph2pool              Phase 1's stress pool (scripts/phase1/base-cell.toml): 20 threads, 4,096 waiting
#   STRESS=ph2tuned             Phase 1's stress settings: that pool, 60,000 responders and Phase 1's stress timers
#   STRESS=ph2light             the same with no planning work (plan_work 0), as Phase 1's 20,000 to 30,000 a second
#   STEP_REPS=3 (default)       runs per step; with 1, the last clean and the first fallen steps are topped up to 3
#   FINISH=0                    stop after the halvings: no top-up and no 5-minute hold (a quick check, not a sweep)
#   STRESS_RULE=peak            judge steps without the pace rule, as Phase 1's stress test (the default for ph2light)
#
# Goes up until two steps in a row fall; then halves the gap between the last clean step and the first fallen one
# twice; then holds the last clean step for 5 minutes. `analysis/phase2_stress_check.py` judges a step from the
# programs' own summaries: clean means no report gave up, every program's p99 under 1 s, and answers at least 95%
# of the 1,000-users cell's rate per user. Run scripts/lab-build.sh first. A step with no cell file gets one.
set -uo pipefail
cd "$(dirname "$0")/.."
HOSTS=${1:?usage: phase2-stress.sh <hosts-file> [step ...]}; shift
STRESS=${STRESS:-ph2stress}
STEP_REPS=${STEP_REPS:-3}
case $STRESS in
  ph2stress) DEFAULT_STEPS="1500 2000 2500 3000 3500 4000 4500"; POOL="" ;;
  ph2pool) DEFAULT_STEPS="3000 5000 7000 9000 11000"; POOL="threads = 20\nqueue_capacity = 4096\n" ;;
  ph2tuned) DEFAULT_STEPS="5000 7000 9000 11000"; POOL="threads = 20\nqueue_capacity = 4096\n" ;;
  ph2light) DEFAULT_STEPS="6000 8000 10000 12000 14000"; POOL="threads = 20\nqueue_capacity = 4096\n" ;;
  *) echo "STRESS is ph2stress, ph2pool, ph2tuned or ph2light" >&2; exit 1 ;;
esac
STEPS=${*:-$DEFAULT_STEPS}
# The no-planning check looks for the peak, as Phase 1's stress test did: a step falls on a report given up, a p99 of
# 1 s or a missing program, not on falling behind the users' pace (STRESS_RULE=peak in the check).
[[ $STRESS == ph2light ]] && export STRESS_RULE=${STRESS_RULE:-peak}
cell_for() {
  local f=experiments/$STRESS-$1.toml what="one step of the Phase 2 stress sweep, raised until it falls (D455)."
  [[ -n $POOL ]] && what="one step of the Phase 2 stress sweep with Phase 1's stress pool, raised until it falls (D455)."
  [[ $STRESS == ph2tuned ]] && what="one step of the Phase 2 stress sweep with Phase 1's stress pool, responders and timers (D455)."
  [[ $STRESS == ph2light ]] && what="one step of the Phase 2 stress sweep with Phase 1's stress settings and no planning work (D455)."
  [[ -f $f ]] || sed -e "1s/users_per_pc=1000/users_per_pc=$1/" -e "2s/.*/# $1 users on each client PC: $what/" \
    -e "/^\[workers\]/a\\${POOL%\\n}" experiments/ph2users-1000.toml | sed '/^$/{N;/^\n$/D}' >"$f"
  [[ -z $POOL ]] && sed -i '/^\[workers\]/{n;/^$/d}' "$f"
  if [[ $STRESS == ph2tuned || $STRESS == ph2light ]] && ! grep -q '^\[timers\]' "$f"; then
    sed -i 's/^responders = .*/responders = 60000/' "$f"
    [[ $STRESS == ph2light ]] && sed -i 's/^plan_work = .*/plan_work = 0/' "$f"
    { echo; sed -n '/^\[timers\]/,$p' scripts/phase1/base-cell.toml; } >>"$f"
  fi
  return 0
}
runs() {  # cell, first run, last run; 2 if the runner failed
  REPS=$3 FIRST_REP=$2 scripts/run-experiments.sh "$HOSTS" full "$1" || { echo "runner exit $? at $1"; return 2; }
}
step() {  # run one step; 0 if clean, 1 if fallen, 2 if the runner failed
  cell_for "$1"
  echo "== step $1 users per PC, $STEP_REPS runs, $(date +%T)"
  runs "$STRESS-$1" 1 "$STEP_REPS" || return 2
  python3 analysis/phase2_stress_check.py "runs/$STRESS/$1"
}
clean=1000; fallen=""; in_a_row=0
for n in $STEPS; do
  step "$n"; rc=$?
  if ((rc == 2)); then echo "stopping: the runner failed"; exit 1; fi
  if ((rc == 0)); then
    [[ -z $fallen ]] && clean=$n
    in_a_row=0
  else
    [[ -z $fallen ]] && fallen=$n
    in_a_row=$((in_a_row + 1))
    ((in_a_row >= 2)) && break
  fi
done
echo "== steps: last clean $clean, first fallen ${fallen:-none}"
if [[ -n $fallen ]]; then
  for _ in 1 2; do
    mid=$(((clean + fallen) / 2 / 50 * 50))
    ((mid <= clean || mid >= fallen)) && break
    step "$mid"; rc=$?
    ((rc == 2)) && exit 1
    if ((rc == 0)); then clean=$mid; else fallen=$mid; fi
  done
  echo "== halvings: last clean $clean, first fallen $fallen"
fi
if [[ ${FINISH:-1} == 0 ]]; then
  echo "== result: last clean $clean, first fallen ${fallen:-none} (FINISH=0: no top-up, no hold)"
  exit 0
fi
if ((STEP_REPS < 3)); then
  for n in $clean ${fallen:-}; do
    ((n > 1000)) || continue
    echo "== top-up $n to 3 runs, $(date +%T)"
    runs "$STRESS-$n" $((STEP_REPS + 1)) 3 || exit 1
    python3 analysis/phase2_stress_check.py "runs/$STRESS/$n"
  done
fi
if ((clean > 1000)); then
  hold=experiments/$STRESS-hold$clean.toml
  [[ -f $hold ]] || sed "2s/.*/# $clean users on each client PC held for 5 minutes: the last clean step of the sweep (D455)./" \
    "experiments/$STRESS-$clean.toml" >"$hold"
  echo "== hold $clean for 5 minutes, $(date +%T)"
  MEASURED=300 runs "$STRESS-hold$clean" 1 1 || exit 1
  python3 analysis/phase2_stress_check.py "runs/$STRESS/hold$clean"
fi
echo "== result: last clean $clean, first fallen ${fallen:-none}"
