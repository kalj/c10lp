#!/bin/bash
# #103 lazy-index measurement (coordinator 20:0x, 28 Dec). Worktree c10lp-103lazy = 0449813 (r3-281's commit, so the
# tables equal the pushed run's) with mapping/classsolve.py, mmindex.py, corpuscheck.py from master 6eee5a7: since
# 0449813 those files change only by the mmindex loader + the C10LP_INDEX_LAZY view (mapping/ lib/ otherwise identical
# in what corpuscheck uses: checked with git diff). chunk23 rebuilt from results/r3-281/edge_hole_all.json.gz (sorted
# targets 10517..10994; its 3,984 hops equal the pushed verdicts' keys). Two runs, one at a time: eager, then lazy.
# Each: /usr/bin/time -v; smaps_rollup sampled every 10 s (last + peak); MemAvailable < 12 GB stops it.
set -u; W=/home/kalle/claude-c10lp-workdir; C=$W/c10lp-103lazy; D=$W/r3-103lazy-run; L=$D/logs
log() { echo "$(date '+%F %T') $*" >> $L/driver.log; }
memav() { awk '/MemAvailable/{print int($2/1048576)}' /proc/meminfo; }
ENVB="C10LP_GOALD=1 C10LP_INDEX=$W/mmidx/corpus_index.mmidx C10LP_FUZZ=$W/c10lp/out/fuzz_corpus C10LP_CC_TRACE=1"
[ -d $C ] && { log "$C exists: STOP"; exit 1; }
git -C $W/c10lp worktree add -q --detach $C 0449813 || exit 1
n=0; while read f; do [ -e $C/$f ] && continue; [ -e $W/c10lp/$f ] || continue; mkdir -p $C/$(dirname $f); cp -p $W/c10lp/$f $C/$f && n=$((n+1)); done < $W/fill-run/copy.txt
cd $C; for f in mapping/classsolve.py mapping/mmindex.py mapping/corpuscheck.py; do git -C $W/c10lp show 6eee5a7:$f > $f; done
log "worktree 0449813 + 3 files from 6eee5a7, $n inputs; sdecode + longindex"
env $ENVB JOBS=8 python3 flow/sdecode.py build > $L/sdecode.log 2>&1; log "sdecode rc=$?: $(tail -1 $L/sdecode.log | cut -c1-100)"
env $ENVB python3 mapping/longindex.py --jobs 12 > $L/longindex.log 2>&1; log "longindex rc=$?"
n=$(python3 -c "import json;print(len(json.load(open('out/strict_switches_goald.json'))))"); h=$(sha256sum out/strict_switches_goald.json | cut -c1-16)
fp=$(env $ENVB C10LP_STRICT=1 python3 -c "import sys;sys.path[:0]=['lib'];import tablefp as T;print(T.fingerprint())" 2>&1 | tail -1)
lh=$(sha256sum out/long_hops_index.pkl | cut -c1-16)
log "tables: strict $n ($h), tablefp $fp, long_hops $lh; expected 581242 / c48e7ac7f9fe31da / 22cc85a1861a267f / ae2143e5a410e50a"
[ "$n/$h/$fp" = "581242/c48e7ac7f9fe31da/22cc85a1861a267f" ] || { log "STOP: tables differ from r3-281"; log "driver finished"; exit 1; }
one() { local k=$1 lz=$2 pk=0 last=""
  setsid env $ENVB C10LP_INDEX_LAZY=$lz bash -c "exec /usr/bin/time -v -o $L/$k.time python3 -u mapping/corpuscheck.py --entry $D/chunk23.json --target R4 --out $D/$k.json.gz --verdicts $D/${k}_verdicts.json.gz" > $L/$k.log 2>&1 &
  local P=$! t0=$(date +%s); sleep 3; local Q=$(pgrep -g $P -x python3 | head -1); log "$k (LAZY=$lz) start PGID $P python pid $Q"
  while kill -0 $P 2>/dev/null; do
    r=$(awk '/^Pss_Anon|^Pss_File|^Pss:/{printf "%s=%.2f ", $1, $2/1048576}' /proc/$Q/smaps_rollup 2>/dev/null); [ -n "$r" ] && { last="$r"; echo "$(date +%T) $r" >> $L/$k.pss; }
    a=$(awk '/^Pss_Anon/{print int($2/1024)}' /proc/$Q/smaps_rollup 2>/dev/null || echo 0); [ "${a:-0}" -gt $pk ] && pk=$a
    m=$(memav); [ $m -lt 12 ] && { log "$k: MemAvailable $m GB < 12: stopping"; kill -TERM -$P; }
    sleep 10; done
  wait $P; local rc=$?; log "$k rc=$rc $(( $(date +%s)-t0 )) s; last smaps: $last; Pss_Anon peak $pk MB; $(grep -E 'Elapsed|Maximum resident' $L/$k.time | tr -s ' \t' ' ' | tr '\n' ';')"; }
until [ $(memav) -ge 20 ]; do sleep 30; done; one eager 0
until [ $(memav) -ge 20 ]; do sleep 30; done; one lazy 1
log "driver finished"
