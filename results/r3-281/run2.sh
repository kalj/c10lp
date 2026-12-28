#!/bin/bash
# r3-281 continued the old way (full index) after run.sh was stopped at 13:43 for the sub-index switch (#103):
# subindex.py at 04ff838 kept 99.3-99.8% of the builds per chunk (no memory saving), so chunk11-51 run as before.
# Same worktree ../c10lp-r3-281 at 0449813, same env, gates and pushes as run.sh. summary_note.txt is appended to summary281.txt.
W=/home/kalle/claude-c10lp-workdir; C=$W/c10lp-r3-281; D=$W/r3-281-run; L=$D/logs; RS=$W/c10lp-results
log() { echo "$(date '+%F %T') $*" >> $L/driver.log; }
memav() { awk '/MemAvailable/{print int($2/1048576)}' /proc/meminfo; }
heavy() { ps -eo args | awk '$1=="python3" && ($2 ~ /corpuscheck\.py$/ || $3 ~ /corpuscheck\.py$/ || $2 ~ /fdetail\.py$/ || $3 ~ /fdetail\.py$/ || ($2=="flow/sdecode.py" && $3=="build"))' | sort -u | wc -l; }
ENVB="C10LP_GOALD=1 C10LP_INDEX=$W/c10lp/out/corpus_index.pkl C10LP_FUZZ=$W/c10lp/out/fuzz_corpus"
push() { local sub=$1 msg=$2; shift 2
  ( exec 9>$W/r3-252-run/logs/push.lock; flock 9; cd $RS && git pull -q --rebase && mkdir -p results/$sub/logs
    for f in "$@"; do case $f in *.log) grep -v '^DBG' $f > results/$sub/logs/$(basename $f);; *) cp -p $f results/$sub/;; esac; done
    git add results/$sub && git commit -q -m "$msg

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_01EsqNNyfVZs1Y2vLbEkpobG" && git push -q ) >> $L/push.log 2>&1 && log "pushed: $msg" || log "push failed: $msg"; }
cd $C || exit 1
[ "$(git rev-parse --short HEAD)" = 0449813 ] || { log "STOP: worktree not at 0449813"; exit 1; }
declare -A PID=() T0=()
fdet() { until [ $(heavy) -lt 3 ] && [ $(memav) -ge 20 ]; do sleep 20; done; env $ENVB nice python3 $D/findings/fdetail.py $D/findings "$@" >> $L/fdetail.log 2>&1; }
done_one() { local k=$1 rc=$2 dt=$(( ($(date +%s)-${T0[$1]})/60 )) c=${1#*_}; log "$k rc=$rc $dt min"
  [ -f $D/cc281_$c.json.gz ] && fdet $c=$D/cc281_$c.json.gz
  push r3-281 "r3-281: $c rc=$rc" $D/cc281_$c.json.gz $D/findings/findings_$c.json $D/r3281_verdicts_$c.json.gz $L/$k.log $L/$k.time $L/driver.log; }
reap() { for k in "${!PID[@]}"; do if ! kill -0 ${PID[$k]} 2>/dev/null; then wait ${PID[$k]}; local rc=$?; unset "PID[$k]"; done_one $k $rc; fi; done; }
todo=( $(ls out/r3281_chunks/ | sed 's/.json$//' | awk '$1 > "chunk10"' | sed 's/^/r281_/') ); last=0
log "run2.sh: ${#todo[@]} r3-281 jobs (${todo[0]}..${todo[-1]}), old way"
while [ ${#todo[@]} -gt 0 ] || [ ${#PID[@]} -gt 0 ]; do
  reap
  if [ ${#todo[@]} -gt 0 ] && [ -f $D/run2.pause ]; then sleep 20; continue; fi
  if [ ${#todo[@]} -gt 0 ] && [ $(heavy) -lt 3 ] && [ $(memav) -ge 20 ] && [ ! -f $W/HOLD ] && [ $(( $(date +%s) - last )) -ge 60 ]; then
    k=${todo[0]}; todo=("${todo[@]:1}"); c=${k#*_}; IN=out/r3281_chunks/$c.json; OUT=$D/cc281_$c.json.gz; VF=$D/r3281_verdicts_$c.json.gz
    setsid env $ENVB C10LP_CC_TRACE=1 bash -c "ulimit -v 40000000; exec /usr/bin/time -v -o $L/$k.time timeout 4800 python3 -u mapping/corpuscheck.py --entry $IN --target R4 --out $OUT --verdicts $VF" > $L/$k.log 2>&1 &
    PID[$k]=$!; T0[$k]=$(date +%s); last=$(date +%s); log "$k start pid/PGID ${PID[$k]}, MemAvailable $(memav) GB"
  fi
  sleep 20
done
python3 $D/summary.py > $D/summary281.txt 2>&1; [ -f $D/summary_note.txt ] && cat $D/summary_note.txt >> $D/summary281.txt
push r3-281 "r3-281: Done" $D/summary281.txt $D/summary.py $D/findings/fdetail.py $L/sdecode.log $L/driver.log $D/run.sh $D/run2.sh
log "driver finished"
