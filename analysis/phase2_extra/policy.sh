#!/usr/bin/env bash
# D527: the election's score under imbalance, interleaved run by run so each score meets the same lab hour.
cd /home/cse1/distributedddd/DIstributedSYstems
for rep in 1 2 3 4 5; do
  for c in ph2polwait ph2polqueue ph2polcpu; do
    echo "== $c-1000 run $rep $(date +%T)"
    FIRST_REP=$rep REPS=$rep GAP=0 REMOTE_DIR=distributedddd/DIstributedSYstems scripts/run-experiments.sh experiments/hosts-ph2 full $c-1000 2>&1 | tail -4
    find "runs/$c/1000/run-$rep" -name '*.jsonl' -print0 | xargs -0 -r -P 16 -n 2 gzip -6
    echo "   $(du -sh runs/$c/1000/run-$rep | cut -f1); $(df -h / | tail -1 | awk '{print $4}') free"
  done
done
rm -f experiments/ph2polwait-1000.toml experiments/ph2polqueue-1000.toml experiments/ph2polcpu-1000.toml
echo "policy series done $(date +%T)"
