#!/usr/bin/env bash
# Analyse batch 1's uncached runs on the five other PCs (idle until batch 2), one worker each, as spread.sh did;
# then the rest of the batch 1 analysis here, where every run is cached and only the summary is written.
cd /home/cse1/distributedddd/DIstributedSYstems
S=/tmp/claude-1004/-home-cse1-distributedddd/35102ee3-1c1d-43df-b539-7f3cc0b743f3/scratchpad
R=distributedddd/DIstributedSYstems
share() {
  local host=$1; shift
  ssh -o BatchMode=yes $host "rm -rf ~/p2an; mkdir -p ~/p2an/runs ~/p2an/out/runs" || { echo "$host: cannot prepare"; return 1; }
  rsync -a .venv/ $host:$R/.venv/ || return 1
  rsync -a analysis/ $host:$R/analysis/ --exclude out || return 1
  for c in "$@"; do ssh -o BatchMode=yes $host "mkdir -p ~/p2an/runs/${c%%/*}"; rsync -a runs/$c $host:p2an/runs/${c%%/*}/ || return 1; done
  echo "$(date +%T) $host copied: $*"
  ssh -o BatchMode=yes $host "cd ~/$R && .venv/bin/python analysis/phase2_stream.py ~/p2an/runs --out ~/p2an/out --jobs 1 > ~/p2an/stream.log 2>&1; echo exit \$? >> ~/p2an/stream.log"
  rsync -a $host:p2an/out/runs/ analysis/out/phase2/runs/
  echo "$(date +%T) $host done: $(ssh -o BatchMode=yes $host 'tail -1 ~/p2an/stream.log')"
}
share cse1@10.40.32.242 ph2users/100 ph2users/1000 &
share cse1@10.40.0.73 ph2users/5000 ph2skew/1000 &
share cse1@10.7.57.129 ph2offline/0 ph2offline/10 &
share cse1@10.40.1.240 ph2offline/30 ph2polwait/1000 &
share cse1@10.40.2.29 ph2polqueue/1000 ph2polcpu/1000 &
wait
echo "$(date +%T) shares back: $(ls analysis/out/phase2/runs | grep -cE 'ph2(users|offline|conflict|skew|pol)|ph2fault-1000') of 42 batch 1 runs cached"
$S/perf-analyse-b1-resume.sh
