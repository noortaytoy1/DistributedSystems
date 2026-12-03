#!/usr/bin/env bash
# Repeat each use case many times through the page while ph2repeat-1000 runs, and sample every PC's processes.
cd /home/cse1/distributedddd/DIstributedSYstems
LOG=$1
HOSTS=(local cse1@10.40.2.29 cse1@10.40.32.242 cse1@10.40.0.73 cse1@10.40.1.240 cse1@10.7.57.129)
NAMES=(client-1 node-1 node-2 node-3 client-2 client-3)
PSAMP='nohup bash -c "while :; do echo T \$(date +%s.%N); ps -C loadgen,node,frontend -o pid=,rss=,pcpu=,comm=; sleep 5; done" > ~/ps-sampler.log 2>&1 & echo $! > ~/ps-sampler.pid'
on(){ if [[ $1 == local ]]; then (cd ~ && bash -c "$2"); else ssh -o BatchMode=yes "$1" "$2"; fi; }
CTL="target/release/ctl --config runs-config/run.toml"
P=http://127.0.0.1:9001
log(){ echo "[$(date +%T.%3N)] $*" | tee -a "$LOG"; }
api(){ log "$1 $2"; curl -s -m 40 -X "$1" "$P$2" >>"$LOG" 2>&1; echo >>"$LOG"; }
until (( $(pgrep -c -x loadgen) >= 10 )); do sleep 1; done
log "load up; sampling processes"
for h in "${HOSTS[@]}"; do on "$h" "$PSAMP"; done
sleep 35
nohup target/release/frontend --config runs-config/run.toml --client-id 11 --listen 127.0.0.1:9001 >runs/current/frontend-11.out 2>&1 &
FE=$!
until curl -s -m 2 $P/api/info >/dev/null; do sleep 0.5; done
log "== conflicts, 20 stagings"
for i in $(seq 1 20); do
  winner=challenger; (( i % 2 == 0 )) && winner=incumbents
  api POST /api/conflicts/stage
  item=$(curl -s $P/api/conflicts | python3 -c 'import sys,json; i=json.load(sys.stdin)["items"][0]; print(i["provider"], i["seq"], i["token"])')
  read -r prov seq tok <<<"$item"
  sleep 1
  api POST "/api/conflicts/resolve?provider=$prov&seq=$seq&token=$tok&winner=$winner"
done
log "== offline and back, 10 times"
for i in $(seq 1 10); do
  api POST "/api/offline/set?on=true"
  api POST "/api/report?zone=$(( i % 5 + 1 ))&severity=3&needs=Medical"
  sleep 5
  api POST "/api/offline/set?on=false"
  sleep 2
done
log "== directory, 12 asks, a node silenced in some"
for i in $(seq 1 12); do
  if (( i % 4 == 0 )); then api POST "/api/node/silence?node=$(( (i / 4) % 3 + 1 ))&ms=6000"; sleep 1; fi
  if (( i % 2 == 0 )); then api GET "/api/directory?zone=$(( i % 5 + 1 ))"; else api GET "/api/directory?capability=Medical"; fi
  sleep 3
done
sleep 8
api GET "/api/directory?zone=2"
log "stopping the page"
kill -INT $FE; sleep 3; kill $FE 2>/dev/null
until ! pgrep -x loadgen >/dev/null; do sleep 2; done
for h in "${HOSTS[@]}"; do on "$h" 'kill $(cat ~/ps-sampler.pid) 2>/dev/null; rm -f ~/ps-sampler.pid'; done
log "done"
