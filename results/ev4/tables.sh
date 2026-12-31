#!/bin/bash
# ev4 step 1 (Tycho 31 Dec): tables at 0aa0f1a at low load while ev3 runs. No prefer list yet: the fingerprint without it
# must equal Tycho's ccce3645dc284b3d (GOALD=1 ENTRY74=1). strict-db/chipdb with the prefer list follow after ev3.
W=/home/kalle/claude-c10lp-workdir; C=$W/c10lp-ev4; L=$W/ev4-run/logs; NP=$W/nextpnr-ev4
log() { echo "$(date '+%F %T') $*" >> $L/driver.log; }
cd $C || exit 1
[ "$(git rev-parse --short HEAD)" = 0aa0f1a ] || { log "STOP: not at 0aa0f1a"; exit 1; }
export C10LP_GOALD=1 C10LP_ENTRY74=1 NEXTPNR_DIR=$NP
unset C10LP_PREFER C10LP_RIM_RULE C10LP_ENTRY56 C10LP_ENTRY106 C10LP_FUZZ_ALLSLOTS
JOBS=4 nice python3 flow/sdecode.py build > $L/sdecode.log 2>&1 || { log "STOP: sdecode build failed"; exit 1; }
log "sdecode: $(tail -1 $L/sdecode.log | cut -c1-110)"
nice python3 mapping/entrybase.py entry74 > $L/entrybase.log 2>&1 || { log "STOP: entrybase: $(tail -1 $L/entrybase.log)"; exit 1; }
log "entrybase: $(tail -1 $L/entrybase.log)"
nice python3 flow/walk_crosscheck.py > $L/walk.log 2>&1 || { log "STOP: walk_crosscheck failed: $(tail -1 $L/walk.log | cut -c1-120)"; exit 1; }
log "walk_crosscheck: $(tail -1 $L/walk.log | cut -c1-120)"
FP=$(C10LP_STRICT=1 python3 -c "import sys;sys.path[:0]=['lib'];import tablefp as T;print(T.fingerprint())")
log "tables fingerprint without prefer: $FP (Tycho: ccce3645dc284b3d)"
[ "$FP" = ccce3645dc284b3d ] && touch $W/ev4-run/tables.ok || log "STOP: fingerprint differs from Tycho's"
log "tables.sh finished"
