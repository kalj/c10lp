#!/bin/bash
# #106 narrow RAM validation (Tycho 1 Jan 06:20): fresh worktree c10lp-rnv106 at research/106-ram 9bb6d08, inputs per copy.txt,
# nextpnr-rnv106 = copy of nextpnr-f1 (uarch C++ unchanged since batch 1; nextpnr/*.py come from the worktree), RAM tables loaded as
# for batch 1 (results ram-in x13/x25 entry + out candidates, --switches c10lp-bl5 strict_switches_goald.json), strict-db + sdecode
# build with C10LP_GOALD=1 C10LP_RAM106=1 (the entry load itself without RAM106, as for batch 1: it refuses while its files are missing).
set -u
W=/home/kalle/claude-c10lp-workdir; C=$W/c10lp-rnv106; L=$W/rnv106-run/logs; NP=$W/nextpnr-rnv106
log() { echo "$(date '+%F %T') $*" >> $L/setup.log; }
[ -e $C ] || git -C $W/c10lp worktree add -q --detach $C 9bb6d08 || { log "worktree add failed"; exit 1; }
[ -e $NP ] || cp -rp $W/nextpnr-f1 $NP || { log "nextpnr copy failed"; exit 1; }
cd $C; n=0; while read f; do [ -e $f ] && continue; [ -e $W/c10lp/$f ] || continue; mkdir -p $(dirname $f); cp -p $W/c10lp/$f $f && n=$((n+1)); done < $W/fill-run/copy.txt
log "worktree at $(git rev-parse --short HEAD), $n inputs; results at $(git -C $W/c10lp-results log -1 --format=%h)"
export NEXTPNR_DIR=$NP C10LP_GOALD=1 C10LP_RAM106=1; unset C10LP_PREFER C10LP_RIM_RULE
D=$W/c10lp-results/results/bench/ram-in
C10LP_RAM106= python3 mapping/m9kramentry.py $D/x13_entry_candidates.json.gz $D/x25_entry_candidates.json.gz $D/x13_out_candidates.json.gz $D/x25_out_candidates.json.gz --switches $W/c10lp-bl5/out/strict_switches_goald.json > $L/entry.log 2>&1 || { log "m9kramentry failed"; exit 1; }
log "entry: $(tail -1 $L/entry.log | cut -c1-200); md5 $(md5sum out/entry106ram_codes.json out/m9kram_strict.json | cut -c1-8 | tr '\n' ' ')"
make strict-db NEXTPNR_DIR=$NP > $L/strictdb.log 2>&1 || { log "strict-db failed"; exit 1; }
log "strict-db: $(tail -1 $L/strictdb.log | cut -c1-150)"
C10LP_STRICT=1 JOBS=8 python3 flow/sdecode.py build > $L/sdecode.log 2>&1 || { log "sdecode failed"; exit 1; }
log "sdecode: $(tail -1 $L/sdecode.log | cut -c1-150)"
FP=$(C10LP_STRICT=1 python3 -c "import sys;sys.path[:0]=['lib'];import tablefp as T;print(T.fingerprint())")
FPF=$(python3 -c "import json;print(json.load(open('out/chipdb-strict.bba.fp'))['tables'])")
log "tables $FP .fp $FPF chipdb $(sha256sum $NP/build-strict/share/himbaechel/c10lp/chipdb-10CL016.bin | cut -c1-16)"
[ "$FP" = "$FPF" ] || { log "fingerprint mismatch"; exit 1; }
log "setup done"; touch $W/rnv106-run/setup.done
