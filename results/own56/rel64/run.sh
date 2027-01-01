#!/bin/bash
# #56 released64 (Tycho 1 Jan ~14:30): the 64 switches of results/own56/released64.json (1cbe203a), default table (no entry flag), at their own
# position: fresh worktree c10lp-rel64 at master 86261969, sdecode C10LP_GOALD=1; tiersample --farspan 4 --hops hops65.json (64 + the #60 control)
# --keys 65 --builds 10 --controls 4 --workers 8 --pack 5 --seed 107101 (>= 2 usable controls each wanted).
set -u; W=/home/kalle/claude-c10lp-workdir; D=$W/rel64-run; L=$D/logs; C=$W/c10lp-rel64; NP=$W/nextpnr-rel64
log() { echo "$(date '+%F %T') $*" >> $L/driver.log; }
for d in $C $NP; do [ -e $d ] && { log "$d exists: STOP"; exit 1; }; done
git -C $W/c10lp worktree add -q --detach $C 86261969 || exit 1
n=0; while read f; do [ -e $C/$f ] && continue; [ -e $W/c10lp/$f ] || continue; mkdir -p $C/$(dirname $f); cp -p $W/c10lp/$f $C/$f && n=$((n+1)); done < $W/fill-run/copy.txt
mkdir -p $NP; for e in $W/nextpnr/* $W/nextpnr/.[!.]*; do [ "$(basename $e)" = build-strict ] && continue; [ -e "$e" ] && cp -a "$e" $NP/; done
export NEXTPNR_DIR=$NP C10LP_GOALD=1; unset C10LP_PREFER C10LP_RIM_RULE C10LP_ENTRY56 C10LP_FUZZ_ROUTED_FILE C10LP_FUZZ_TRANSLATE
log "worktree $(git -C $C rev-parse --short HEAD), $n inputs; git status $(git -C $C status --porcelain | wc -l) lines"
( cd $C && JOBS=8 python3 flow/sdecode.py build > $L/sdecode.log 2>&1 ) || { log "STOP: sdecode failed"; exit 1; }
log "sdecode (default goal D): $(tail -1 $L/sdecode.log | cut -c1-90)"
mkdir -p $C/out/rel64_builds
( cd $C && C10LP_FUZZ=$C/out/rel64_builds timeout 3600 /usr/bin/time -v -o $L/probe.time python3 -u mapping/tiersample.py --farspan 4 --hops $D/hops65.json --keys 65 --builds 10 --controls 4 --workers 8 --pack 5 --seed 107101 --out out/rel64.json > $L/probe.log 2>&1 ); log "tiersample rc=$? $(find $C/out/rel64_builds -name '*.rbf' | wc -l) builds"
cp -p $C/out/rel64.json $D/ 2>/dev/null; log "driver finished"; touch $D/done
