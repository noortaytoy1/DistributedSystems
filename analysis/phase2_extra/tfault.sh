#!/usr/bin/env bash
cd /home/cse1/distributedddd/DIstributedSYstems
for rep in 1 2 3; do
  echo "== ph2tfault-6000 run $rep $(date +%T)"
  FIRST_REP=$rep REPS=$rep GAP=0 REMOTE_DIR=distributedddd/DIstributedSYstems scripts/run-experiments.sh experiments/hosts-ph2 full ph2tfault-6000 2>&1 | tail -5
  find "runs/ph2tfault/6000/run-$rep" -name '*.jsonl' -print0 | xargs -0 -r -P 16 -n 2 gzip -6
  echo "   $(du -sh runs/ph2tfault/6000/run-$rep | cut -f1); $(df -h / | tail -1 | awk '{print $4}') free"
done
echo "tfault done $(date +%T)"
