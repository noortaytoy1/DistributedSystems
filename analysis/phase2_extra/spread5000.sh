#!/usr/bin/env bash
# The three users-5000 runs of batch 1, one per idle PC, with the per-request node lines left out (P2_DROP, D452).
cd /home/cse1/distributedddd/DIstributedSYstems
R=distributedddd/DIstributedSYstems
DROP=request_received,bid_sent,bid_round_closed,commit
one() { local host=$1 run=$2
  ssh -o BatchMode=yes $host "rm -rf ~/p2big; mkdir -p ~/p2big/runs/ph2users/5000 ~/p2big/out/runs"
  rsync -a .venv/ $host:$R/.venv/; rsync -a analysis/ $host:$R/analysis/ --exclude out
  rsync -a runs/ph2users/5000/$run $host:p2big/runs/ph2users/5000/
  ssh -o BatchMode=yes $host "cd ~/$R && P2_DROP=$DROP .venv/bin/python analysis/phase2_stream.py ~/p2big/runs --out ~/p2big/out --jobs 1 > ~/p2big/stream.log 2>&1; echo exit \$? >> ~/p2big/stream.log"
  rsync -a $host:p2big/out/runs/ analysis/out/phase2/runs/
  echo "$(date +%T) $host $run: $(ssh -o BatchMode=yes $host 'tail -1 ~/p2big/stream.log')"
}
one cse1@10.40.0.73 run-1 & one cse1@10.7.57.129 run-2 & one cse1@10.40.32.242 run-3 & wait
echo "users-5000 analysed: $(ls analysis/out/phase2/runs/ph2users-5000-run-*.json 2>/dev/null | wc -l) of 3"
