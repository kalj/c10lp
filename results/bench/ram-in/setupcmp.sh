#!/bin/bash
# X13_Y11 old vs new entry (Tycho 1 Jan 07:40): setupcmp.sh TAG X13_ENTRY.json.gz -> worktree c10lp-x13TAG at e9893b6, nextpnr-x13TAG
# (a copy of nextpnr-rc106: same binary), RAM tables as the comb run except the X13 entry file; strict-db, sdecode, fp check.
set -u
W=/home/kalle/claude-c10lp-workdir; T=$1; X13=$2; C=$W/c10lp-x13$T; N=$W/nextpnr-x13$T; L=$W/rc106-run/cmp/logs_$T
mkdir -p $L; log() { echo "$(date '+%F %T') $*" >> $L/setup.log; }
[ -e $C ] || git -C $W/c10lp worktree add -q --detach $C e9893b6 || { log "worktree add failed"; exit 1; }
[ -e $N ] || cp -rp $W/nextpnr-rc106 $N || { log "nextpnr copy failed"; exit 1; }
cd $C; n=0; while read f; do [ -e $f ] && continue; [ -e $W/c10lp/$f ] || continue; mkdir -p $(dirname $f); cp -p $W/c10lp/$f $f && n=$((n+1)); done < $W/fill-run/copy.txt
log "worktree at $(git rev-parse --short HEAD), $n inputs; binary $(sha256sum $N/build/nextpnr-himbaechel | cut -c1-16); X13 entry $X13 md5 $(zcat $X13 | md5sum | cut -c1-8)"
export NEXTPNR_DIR=$N C10LP_GOALD=1 C10LP_RAM106=1; unset C10LP_PREFER C10LP_RIM_RULE
D=$W/c10lp-results/results/bench/ram-in
C10LP_RAM106= python3 mapping/m9kramentry.py $X13 $D/x25_entry_candidates.json.gz $D/x13_out_candidates.json.gz $D/x25_out_candidates.json.gz --switches $W/c10lp-bl5/out/strict_switches_goald.json > $L/entry.log 2>&1 || { log "m9kramentry failed"; exit 1; }
log "entry: md5 $(md5sum out/entry106ram_codes.json out/m9kram_strict.json | cut -c1-8 | tr '\n' ' '); $(grep X13_Y11 $L/entry.log | tail -1 | cut -c1-200)"
make strict-db NEXTPNR_DIR=$N > $L/strictdb.log 2>&1 || { log "strict-db failed"; exit 1; }
C10LP_STRICT=1 JOBS=8 python3 flow/sdecode.py build > $L/sdecode.log 2>&1 || { log "sdecode failed"; exit 1; }
FP=$(C10LP_STRICT=1 python3 -c "import sys;sys.path[:0]=['lib'];import tablefp as T;print(T.fingerprint())")
FPF=$(python3 -c "import json;print(json.load(open('out/chipdb-strict.bba.fp'))['tables'])")
log "tables $FP .fp $FPF chipdb $(sha256sum $N/build-strict/share/himbaechel/c10lp/chipdb-10CL016.bin | cut -c1-16)"
[ "$FP" = "$FPF" ] || { log "fingerprint mismatch"; exit 1; }
log "setup done"; touch $L/setup.done
