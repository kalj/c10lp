#!/bin/bash
# r3-263 setup (coordinator message 2026-12-23 ~16:40): #71's entry is on by default in goal D since 819f6ad; rebuild the SHARED
# ../nextpnr build-strict at 819f6ad (default settings: C10LP_GOALD=1, no C10LP_ENTRY71 override) in ../c10lp-r3-263, check the
# tables fingerprint, sdecode build (expect strict 560,158). The filler was stopped with fill-run/STOP at 16:43 (all four drivers
# logged "driver finished" by 16:44:25); fill-run/move263 moves it to 819f6ad after STRICTDB_DONE. The validation batches follow
# separately (region assignment pending the coordinator's answer).
set -u
W=/home/kalle/claude-c10lp-workdir; C=$W/c10lp-r3-263; D=$W/r3-263-run; L=$D/logs; COMMIT=819f6ad
log() { echo "$(date) $*" >> "$L/driver.log"; }
cd "$C" || exit 1
[ "$(git rev-parse --short=7 HEAD)" = $COMMIT ] || { log "worktree not at $COMMIT"; exit 1; }
for d in logs logsC logsD logsE; do tail -1 $W/fill-run/$d/driver.log | grep -q "driver finished" || { log "filler $d still running"; exit 1; }; done
[ -f $W/fill-run/STOP ] || { log "fill-run/STOP missing"; exit 1; }
unset C10LP_ENTRY71; export C10LP_GOALD=1
S=ok
step() { local name=$1; shift; log "setup: $name"; if ! "$@" > "$L/setup_$name.log" 2>&1; then S="$name failed (rc=$?)"; log "$S"; return 1; fi; }
t0=$(date +%s)
step strictdb make strict-db
SDB=$(tail -1 "$L/setup_strictdb.log" 2>/dev/null | cut -c1-80)
FP="?"
if [ "$S" = ok ]; then
  FP=$(C10LP_STRICT=1 python3 -c "import sys,json;sys.path[:0]=['lib'];import tablefp as T;f=T.fingerprint();g=json.load(open('out/chipdb-strict.bba.fp'))['tables'];print(f if f==g else 'MISMATCH '+f+' '+g)")
  case "$FP" in MISMATCH*) S="chipdb fingerprint $FP"; log "$S";; esac
fi
[ "$S" = ok ] && step sdecode env JOBS=8 python3 flow/sdecode.py build
tail -1 "$L/setup_sdecode.log" > "$D/val263.txt" 2>/dev/null
SHA=$(sha256sum $W/nextpnr/build-strict/share/himbaechel/c10lp/chipdb-10CL016.bin 2>/dev/null | cut -c1-16)
log "setup $S ($(( ($(date +%s)-t0)/60 )) min), tables $FP, chipdb $SDB, shared bin sha256 $SHA, sdecode: $(cat $D/val263.txt)"
[ "$S" = ok ] && touch "$D/STRICTDB_DONE"
log "setup finished"
