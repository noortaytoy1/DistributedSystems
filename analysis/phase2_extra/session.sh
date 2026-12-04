#!/usr/bin/env bash
# Drive the demonstration page through every scenario while the session run's load is on (2026-12-03).
cd /home/cse1/distributedddd/DIstributedSYstems
LOG=${1:?log}
CTL="target/release/ctl --config runs-config/run.toml"
P=http://127.0.0.1:9001
log(){ echo "[$(date +%T.%3N)] $*" | tee -a "$LOG"; }
api(){ log "$1 $2"; curl -s -m 30 -X "$1" "$P$2" >>"$LOG" 2>&1; echo >>"$LOG"; }
ctl(){ log "ctl $*"; $CTL "$@" >>"$LOG" 2>&1; }
log "waiting for the session's load programs"
until (( $(pgrep -c -x loadgen) >= 10 )); do sleep 1; done
log "load programs up: $(pgrep -c -x loadgen) on PC 1; waiting out the warm-up"
sleep 35
nohup target/release/frontend --config runs-config/run.toml --client-id 11 --listen 127.0.0.1:9001 >runs/current/frontend-11.out 2>&1 &
FE=$!
until curl -s -m 2 $P/api/info >/dev/null; do sleep 0.5; done
api GET /api/info
ctl status
log "== scene 1: normal operation"
for z in 2 3 1; do api POST "/api/report?zone=$z&severity=4&needs=Medical"; sleep 2; done
log "== scene 2: load imbalance, node 2 at five times the work for 60 s"
ctl skew --node 2 --work 5000
sleep 60
ctl skew --node 2 --work 1000
log "== scene 3: server failure, node 3 silenced for 20 s"
ctl silence --node 3 --ms 20000
sleep 2
api POST "/api/report?zone=2&severity=5&needs=Medical"
ctl status
sleep 3
api POST "/api/report?zone=4&severity=3&needs=Medical"
log "== scene 4: recovery"
for i in $(seq 1 25); do
  sleep 2
  out=$($CTL status 2>&1)
  if [[ $i -gt 8 ]] && ! grep -q 'silenced = true\|true  *true' <<<"$out"; then :; fi
  echo "[$(date +%T.%3N)] status poll $i" >>"$LOG"; echo "$out" >>"$LOG"
done
log "== scenario 5: peer discovery"
api GET "/api/directory?zone=3"
api GET "/api/directory?capability=Medical"
api POST "/api/node/silence?node=2&ms=8000"
sleep 1
api GET "/api/directory?zone=3"
sleep 12
api GET "/api/directory?zone=3"
log "== scenario 6: direct P2P exchange"
api POST "/api/zone/follow?zone=2"
sleep 2
api POST "/api/report?zone=2&severity=3&needs=Medical"
sleep 20
api GET /api/zone/updates
log "== scenario 7: offline peer"
api POST "/api/offline/set?on=true"
api POST "/api/report?zone=2&severity=3&needs=Medical"
sleep 10
api POST "/api/offline/set?on=false"
sleep 4
api GET /api/zone/updates
log "== scenario 8: conflicting claim, twice"
for winner in challenger incumbents; do
  api POST /api/conflicts/stage
  sleep 1
  item=$(curl -s $P/api/conflicts | python3 -c 'import sys,json; i=json.load(sys.stdin)["items"][0]; print(i["provider"], i["seq"], i["token"])')
  read -r prov seq tok <<<"$item"
  log "newest staged: provider $prov seq $seq token $tok"
  sleep 3
  api POST "/api/conflicts/resolve?provider=$prov&seq=$seq&token=$tok&winner=$winner"
  sleep 2
done
api GET /api/conflicts
log "== after: status"
ctl status
sleep 5
log "stopping the page"
kill -INT $FE; sleep 3; kill $FE 2>/dev/null
log "done"
