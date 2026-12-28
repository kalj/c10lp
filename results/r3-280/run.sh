#!/bin/bash
# r3-280 (coordinator 08:20 + table message): #56's corpus check again with the three-way control rule (default since
# bccb184), the 5,658 candidates (results/local-56/entry56_candidates.json.gz, sha256 3df5c4ed5f836911 = r3-276's) in the
# same 12 chunks (11 x 472 + 466, key order), full index, --target R4, TRACE=1, long_hops_index fmt 3, C10LP_FUZZ.
# Setup: worktree ../c10lp-r3-280 checked out at $COMMIT (expect.txt: COMMIT N DB); sdecode at the commit must give N
# switches and the strict chipdb (nextpnr/c10lp_arch_gen.py + bbasm, local) sha256 DB, else STOP.
# Chunks: < 3 heavy processes, MemAvailable >= 20 GB, one start per 60 s; per chunk fdetail + push to results/r3-280/.
W=/home/kalle/claude-c10lp-workdir; C=$W/c10lp-r3-280; D=$W/r3-280-run; L=$D/logs; RS=$W/c10lp-results
read COMMIT EXPN EXPDB EXPJS < $D/expect.txt
log() { echo "$(date '+%F %T') $*" >> $L/driver.log; }
memav() { awk '/MemAvailable/{print int($2/1048576)}' /proc/meminfo; }
heavy() { ps -eo args | awk '$1=="python3" && ($2 ~ /corpuscheck\.py$/ || $3 ~ /corpuscheck\.py$/ || $2 ~ /fdetail\.py$/ || $3 ~ /fdetail\.py$/ || ($2=="flow/sdecode.py" && $3=="build"))' | sort -u | wc -l; }
ENVB="C10LP_GOALD=1 C10LP_INDEX=$W/c10lp/out/corpus_index.pkl C10LP_FUZZ=$W/c10lp/out/fuzz_corpus"
push() { local msg=$1; shift
  ( exec 9>$W/r3-252-run/logs/push.lock; flock 9; cd $RS && git pull -q --rebase && mkdir -p results/r3-280/logs
    for f in "$@"; do case $f in *.log) grep -v '^DBG' $f > results/r3-280/logs/$(basename $f);; *) cp -p $f results/r3-280/;; esac; done
    git add results/r3-280 && git commit -q -m "$msg

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_01EsqNNyfVZs1Y2vLbEkpobG" && git push -q ) >> $L/push.log 2>&1 && log "pushed: $msg" || log "push failed: $msg"; }
cd $C || exit 1
git checkout -q --detach $COMMIT || { log "STOP: checkout $COMMIT failed"; log "driver finished"; exit 1; }
log "worktree at $(git log --oneline -1 | cut -c1-100)"
env $ENVB JOBS=8 /usr/bin/time -v -o $L/sdecode.time python3 flow/sdecode.py build > $L/sdecode.log 2>&1; log "sdecode rc=$? $(tail -1 $L/sdecode.log | cut -c1-60)"
n=$(python3 -c "import json;print(len(json.load(open('out/strict_switches_goald.json'))))"); h=$(sha256sum out/strict_switches_goald.json | cut -c1-16)
fp=$(env $ENVB C10LP_STRICT=1 python3 -c "import sys;sys.path[:0]=['lib'];import tablefp as T;print(T.fingerprint())" 2>&1 | tail -1)
rm -f out/chipdb-strict.bba out/chipdb-10CL016-check.bin
env $ENVB C10LP_STRICT=1 python3 nextpnr/c10lp_arch_gen.py ../nextpnr out/chipdb-strict.bba > $L/archgen.log 2>&1 && ../nextpnr/build/bba/bbasm --l out/chipdb-strict.bba out/chipdb-10CL016-check.bin >> $L/archgen.log 2>&1
db=$(sha256sum out/chipdb-10CL016-check.bin 2>/dev/null | cut -c1-16); rm -f out/chipdb-strict.bba
lh=$(sha256sum out/long_hops_index.pkl | cut -c1-16)
log "strict_switches_goald $n switches, sha256 $h; tablefp $fp; strict chipdb (local) $db; long_hops_index $lh; entry56 $(sha256sum out/entry56_candidates.json | cut -c1-16)"
{ echo "# r3-280: #56 corpus check with the three-way control rule (default), master $(git rev-parse --short HEAD); 5,658 candidates (entry56_candidates.json $(sha256sum out/entry56_candidates.json | cut -c1-16), = r3-276's), 12 chunks (11 x 472 + 466), full index (161,911 builds), --target R4, C10LP_CC_TRACE=1"
  echo "# setup: strict_switches_goald $n switches (sha256 $h), tablefp $fp, strict chipdb $db (expected $EXPN / $EXPDB / json $EXPJS), long_hops_index fmt 3 $lh, C10LP_FUZZ set"
  echo "# comparison: r3-276 CTL=all chunks (../r3-276ctl-run, results/r3-276/ctlall/)"; } > $D/summary.hdr
if [ "$n" != "$EXPN" ] || [ "$db" != "$EXPDB" ] || [ "$h" != "$EXPJS" ]; then log "STOP: strict table $n / $db / $h is not $EXPN / $EXPDB / $EXPJS"; push "r3-280: STOPPED, strict table $n / $db / $h is not $EXPN / $EXPDB / $EXPJS" $D/summary.hdr $L/driver.log; log "driver finished"; exit 1; fi
push "r3-280: started at $(git rev-parse --short HEAD) (strict $n, chipdb $db)" $D/summary.hdr $D/run.sh $L/driver.log
declare -A PID=() T0=()
fdet() { until [ $(heavy) -lt 3 ] && [ $(memav) -ge 20 ]; do sleep 20; done; env $ENVB nice python3 $D/findings/fdetail.py $D/findings "$@" >> $L/fdetail.log 2>&1; }
done_one() { local k=$1 rc=$2 dt=$(( ($(date +%s)-${T0[$1]})/60 )); log "$k rc=$rc $dt min"
  [ -f $D/cc280_$k.json.gz ] && fdet $k=$D/cc280_$k.json.gz
  push "r3-280: $k rc=$rc" $D/cc280_$k.json.gz $D/findings/findings_$k.json $L/$k.log $L/$k.time $L/driver.log; }
reap() { for k in "${!PID[@]}"; do if ! kill -0 ${PID[$k]} 2>/dev/null; then wait ${PID[$k]}; local rc=$?; unset "PID[$k]"; done_one $k $rc; fi; done; }
todo=( $(ls out/entry56_chunks/ | sed 's/.json$//') ); last=0
log "${#todo[@]} chunks: ${todo[*]}"
while [ ${#todo[@]} -gt 0 ] || [ ${#PID[@]} -gt 0 ]; do
  reap
  if [ ${#todo[@]} -gt 0 ] && [ $(heavy) -lt 3 ] && [ $(memav) -ge 20 ] && [ ! -f $W/HOLD ] && [ $(( $(date +%s) - last )) -ge 60 ]; then
    e=${todo[0]}; todo=("${todo[@]:1}")
    setsid env $ENVB C10LP_CC_TRACE=1 bash -c "ulimit -v 40000000; exec /usr/bin/time -v -o $L/$e.time timeout 4800 python3 -u mapping/corpuscheck.py --entry out/entry56_chunks/$e.json --target R4 --out $D/cc280_$e.json.gz" > $L/$e.log 2>&1 &
    PID[$e]=$!; T0[$e]=$(date +%s); last=$(date +%s); log "$e start pid/PGID ${PID[$e]}, MemAvailable $(memav) GB"
  fi
  sleep 20
done
python3 $D/summary.py > $D/summary280.txt 2>&1
push "r3-280: Done" $D/summary280.txt $D/summary.py $D/findings/fdetail.py $L/sdecode.log $L/driver.log
log "driver finished"
