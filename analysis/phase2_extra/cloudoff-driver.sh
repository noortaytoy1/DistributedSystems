#!/usr/bin/env bash
# Cloud-off check (D532): the users register and run with the cloud up; then all three nodes are silenced together
# for 20 s, and a new program of 20 users starts during the silence; then the cloud comes back.
cd /home/cse1/distributedddd/DIstributedSYstems
LOG=${1:?log}
CTL="target/release/ctl --config runs-config/run.toml"
log(){ echo "[$(date +%T.%3N)] $*" | tee -a "$LOG"; }
log "waiting for the load programs"
until (( $(pgrep -c -x loadgen) >= 10 )); do sleep 1; done
log "load programs up: $(pgrep -c -x loadgen) on PC 1; 90 s with the cloud up"
sleep 90
log "status before"; $CTL status >>"$LOG" 2>&1
log "== cloud off: silence nodes 1, 2 and 3 for 20 s (the most a silence may last)"
for n in 1 2 3; do $CTL silence --node $n --ms 20000 >>"$LOG" 2>&1 & done; wait
log "all three silenced"
sleep 3
log "== a new program of 20 users starts while the cloud is off (client 19000)"
nohup scripts/start-users.sh --config runs-config/run.toml --machine 1 --batch 9 --users 20 --programs 1 --pattern random --duration-s 120 --out runs/current > runs/current/late-users.out 2>&1 &
sleep 10
log "status during"; $CTL status >>"$LOG" 2>&1
sleep 10
log "== cloud back (20 s over)"
for i in 1 2 3 4 5 6; do sleep 5; log "status after $((i*5)) s"; $CTL status >>"$LOG" 2>&1; done
log "discover zone 1..5 after"
for z in 0 1 2 3 4 5; do $CTL discover --zone $z --limit 200 >>"$LOG" 2>&1; done
log "driver done"
