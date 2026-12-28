#!/bin/bash
# r3-278v + r3-281 (coordinator 11:00, Kepler on #102), worktree ../c10lp-r3-281 at 0449813 (adds corpuscheck --verdicts).
# Waits for r3-280's driver ("driver finished"). Setup: sdecode + local strict chipdb must give 581,242 / 266bbf9d64d555f1 /
# json c48e7ac7f9fe31da, else STOP. long_hops_index fmt 3 ae2143e5a410e50a, C10LP_FUZZ, full index, three-way default,
# --target R4, TRACE=1.
# r3-278v: r3-278's 24 chunks rebuilt unchanged (mkentry.py, entry71/78_codes.json = git blobs, 42,421 / 11,420), with
#   --verdicts; push only the verdicts files to results/r3-278/verdicts/ (outputs kept locally for the comparison).
# r3-281: out/edge_hole_all.json.gz (results/r3-281, 24,361 targets / 142,155 switches) in 51 chunks of <= 478 sorted
#   targets, with --verdicts; per chunk push output, findings + undecided (fdetail), verdicts to results/r3-281/.
# Chunks: < 3 heavy processes, MemAvailable >= 20 GB, no HOLD, one start per 60 s.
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
until grep -qE '^20[0-9-]+ [0-9:]+ driver finished$' $W/r3-280-run/logs/driver.log; do sleep 30; done
log "r3-280 driver finished; starting"
cd $C || exit 1
[ "$(git rev-parse --short HEAD)" = 0449813 ] || { log "STOP: worktree not at 0449813"; log "driver finished"; exit 1; }
env $ENVB JOBS=8 /usr/bin/time -v -o $L/sdecode.time python3 flow/sdecode.py build > $L/sdecode.log 2>&1; log "sdecode rc=$? $(tail -1 $L/sdecode.log | cut -c1-60)"
n=$(python3 -c "import json;print(len(json.load(open('out/strict_switches_goald.json'))))"); h=$(sha256sum out/strict_switches_goald.json | cut -c1-16)
fp=$(env $ENVB C10LP_STRICT=1 python3 -c "import sys;sys.path[:0]=['lib'];import tablefp as T;print(T.fingerprint())" 2>&1 | tail -1)
rm -f out/chipdb-strict.bba out/chipdb-10CL016-check.bin
env $ENVB C10LP_STRICT=1 python3 nextpnr/c10lp_arch_gen.py ../nextpnr out/chipdb-strict.bba > $L/archgen.log 2>&1 && ../nextpnr/build/bba/bbasm --l out/chipdb-strict.bba out/chipdb-10CL016-check.bin >> $L/archgen.log 2>&1
db=$(sha256sum out/chipdb-10CL016-check.bin 2>/dev/null | cut -c1-16); rm -f out/chipdb-strict.bba
lh=$(sha256sum out/long_hops_index.pkl | cut -c1-16)
log "strict_switches_goald $n switches, sha256 $h; tablefp $fp; strict chipdb (local) $db; long_hops_index $lh"
{ echo "# master $(git rev-parse --short HEAD); strict_switches_goald $n switches (sha256 $h), tablefp $fp, strict chipdb $db (expected 581242 / 266bbf9d64d555f1 / json c48e7ac7f9fe31da), long_hops_index fmt 3 $lh, C10LP_FUZZ, full index (161,911 builds), three-way default, --target R4, C10LP_CC_TRACE=1"; } > $D/summary.hdr
if [ "$n" != 581242 ] || [ "$db" != 266bbf9d64d555f1 ] || [ "$h" != c48e7ac7f9fe31da ]; then log "STOP: strict table $n / $db / $h"; push r3-281 "r3-281: STOPPED, strict table $n / $db / $h" $D/summary.hdr $L/driver.log; log "driver finished"; exit 1; fi
push r3-281 "r3-281 + r3-278v: started at $(git rev-parse --short HEAD) (strict $n, chipdb $db)" $D/summary.hdr $D/run.sh $L/driver.log
declare -A PID=() T0=()
fdet() { until [ $(heavy) -lt 3 ] && [ $(memav) -ge 20 ]; do sleep 20; done; env $ENVB nice python3 $D/findings/fdetail.py $D/findings "$@" >> $L/fdetail.log 2>&1; }
done_one() { local k=$1 rc=$2 dt=$(( ($(date +%s)-${T0[$1]})/60 )) c=${1#*_}; log "$k rc=$rc $dt min"
  case $k in
    v278_*) push r3-278/verdicts "r3-278v: $c verdicts rc=$rc" $D/v278/r3278_verdicts_$c.json.gz;;
    *) [ -f $D/cc281_$c.json.gz ] && fdet $c=$D/cc281_$c.json.gz
       push r3-281 "r3-281: $c rc=$rc" $D/cc281_$c.json.gz $D/findings/findings_$c.json $D/r3281_verdicts_$c.json.gz $L/$k.log $L/$k.time $L/driver.log;;
  esac; }
reap() { for k in "${!PID[@]}"; do if ! kill -0 ${PID[$k]} 2>/dev/null; then wait ${PID[$k]}; local rc=$?; unset "PID[$k]"; done_one $k $rc; fi; done; }
todo=( $(ls out/entry278_chunks/ | sed 's/.json$//; s/^/v278_/') $(ls out/r3281_chunks/ | sed 's/.json$//; s/^/r281_/') ); last=0; ph=v278
log "${#todo[@]} jobs: 24 r3-278v + $(ls out/r3281_chunks | wc -l) r3-281"
while [ ${#todo[@]} -gt 0 ] || [ ${#PID[@]} -gt 0 ]; do
  reap
  if [ $ph = v278 ] && [[ ${todo[0]:-r281} == r281_* ]] && ! printf '%s\n' "${!PID[@]}" | grep -q '^v278_'; then
    python3 $D/summary.py v278 > $D/summary278v.txt 2>&1; push r3-278/verdicts "r3-278v: Done (24 verdicts files)" $D/summary278v.txt $D/summary.py; ph=r281; log "r3-278v done"; fi
  if [ ${#todo[@]} -gt 0 ] && [ $(heavy) -lt 3 ] && [ $(memav) -ge 20 ] && [ ! -f $W/HOLD ] && [ $(( $(date +%s) - last )) -ge 60 ]; then
    k=${todo[0]}; todo=("${todo[@]:1}"); c=${k#*_}
    if [[ $k == v278_* ]]; then IN=out/entry278_chunks/$c.json; OUT=$D/v278/cc278v_$c.json.gz; VF=$D/v278/r3278_verdicts_$c.json.gz
    else IN=out/r3281_chunks/$c.json; OUT=$D/cc281_$c.json.gz; VF=$D/r3281_verdicts_$c.json.gz; fi
    setsid env $ENVB C10LP_CC_TRACE=1 bash -c "ulimit -v 40000000; exec /usr/bin/time -v -o $L/$k.time timeout 4800 python3 -u mapping/corpuscheck.py --entry $IN --target R4 --out $OUT --verdicts $VF" > $L/$k.log 2>&1 &
    PID[$k]=$!; T0[$k]=$(date +%s); last=$(date +%s); log "$k start pid/PGID ${PID[$k]}, MemAvailable $(memav) GB"
  fi
  sleep 20
done
[ $ph = v278 ] && { python3 $D/summary.py v278 > $D/summary278v.txt 2>&1; push r3-278/verdicts "r3-278v: Done (24 verdicts files)" $D/summary278v.txt $D/summary.py; }
python3 $D/summary.py > $D/summary281.txt 2>&1
push r3-281 "r3-281: Done" $D/summary281.txt $D/summary.py $D/findings/fdetail.py $L/sdecode.log $L/driver.log
log "driver finished"
