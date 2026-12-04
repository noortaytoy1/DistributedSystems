#!/usr/bin/env bash
# Four runs with every PC's network interfaces sampled each second (2026-12-03).
cd /home/cse1/distributedddd/DIstributedSYstems
HOSTS=(local cse1@10.40.2.29 cse1@10.40.32.242 cse1@10.40.0.73 cse1@10.40.1.240 cse1@10.7.57.129)
NAMES=(client-1 node-1 node-2 node-3 client-2 client-3)
SAMPLER='nohup bash -c "while :; do echo T \$(date +%s.%N); grep : /proc/net/dev; sleep 1; done" > ~/bw-sampler.log 2>&1 & echo $! > ~/bw-sampler.pid'
on(){ if [[ $1 == local ]]; then (cd ~ && bash -c "$2"); else ssh -o BatchMode=yes "$1" "$2"; fi; }
for cell in ph2bw-users1000 ph2bw-users5000 ph2bw-tuned9000 ph2bw-light8500; do
  echo "== $cell $(date +%T)"
  for h in "${HOSTS[@]}"; do on "$h" "$SAMPLER"; done
  WARMUP=30 MEASURED=120 REPS=1 GAP=0 REMOTE_DIR=distributedddd/DIstributedSYstems scripts/run-experiments.sh experiments/hosts-ph2 full "$cell" 2>&1 | tail -4
  for h in "${HOSTS[@]}"; do on "$h" 'kill $(cat ~/bw-sampler.pid) 2>/dev/null; rm -f ~/bw-sampler.pid'; done
  out="runs/ph2bw/${cell#ph2bw-}/run-1"
  for i in "${!HOSTS[@]}"; do
    if [[ ${HOSTS[$i]} == local ]]; then cp ~/bw-sampler.log "$out/bw-${NAMES[$i]}.log"; else scp -q "${HOSTS[$i]}:bw-sampler.log" "$out/bw-${NAMES[$i]}.log"; fi
  done
  find "$out" -name '*.jsonl' -print0 | xargs -0 -r -P 16 -n 2 gzip -6
  echo "   $(du -sh "$out" | cut -f1) kept; $(df -h / | tail -1 | awk '{print $4}') free"
done
echo "series done $(date +%T)"
