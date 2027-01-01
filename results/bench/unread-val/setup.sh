#!/bin/bash
# #106 unread-val (Tycho 1 Jan ~12:20): fresh worktree c10lp-uv106 at research/106-multi f059757 (nextpnr/ unchanged since f339b5d); (copy.txt inputs, cp -p; RAM tables are
# committed there: no m9kramentry). nextpnr-uv106 = a copy of nextpnr-mv106 (binary ee1851ea in build/ and build-strict/).
# uarch checked against the worktree's. git status clean; strict-db; binaries checked after it; sdecode; fingerprint. C10LP_GOALD=1 C10LP_RAM106=1.
# clean; strict-db; binaries checked after it; sdecode; fingerprint. C10LP_GOALD=1 C10LP_RAM106=1.
set -u
W=/home/kalle/claude-c10lp-workdir; C=$W/c10lp-uv106; L=$W/uv106-run/logs; N=$W/nextpnr-uv106; WANT=ee1851ea4d63ea74
log() { echo "$(date '+%F %T') $*" >> $L/setup.log; }
bins() { echo "build $(sha256sum $N/build/nextpnr-himbaechel | cut -c1-16) build-strict $(sha256sum $N/build-strict/nextpnr-himbaechel | cut -c1-16)"; }
[ -e $C ] || git -C $W/c10lp worktree add -q --detach $C f059757c || { log "worktree add failed"; exit 1; }
cd $C; n=0; while read f; do [ -e $f ] && continue; [ -e $W/c10lp/$f ] || continue; mkdir -p $(dirname $f); cp -p $W/c10lp/$f $f && n=$((n+1)); done < $W/fill-run/copy.txt
log "worktree at $(git rev-parse --short HEAD), $n inputs; git status: $(git status --porcelain | wc -l) lines"
[ -z "$(git status --porcelain)" ] || { log "git status not clean"; exit 1; }
if [ ! -e $N ]; then
  cp -rp $W/nextpnr-mv106 $N || { log "nextpnr copy failed"; exit 1; }
  cp -p $N/build/nextpnr-himbaechel $N/build-strict/nextpnr-himbaechel
fi
diff -rq $C/nextpnr/uarch $N/himbaechel/uarch/c10lp > /dev/null || { log "uarch differs from the worktree's"; exit 1; }
log "nextpnr-uv106: $(bins); uarch = the worktree's"
[ "$(bins)" = "build $WANT build-strict $WANT" ] || { log "binary not $WANT"; exit 1; }
export NEXTPNR_DIR=$N C10LP_GOALD=1 C10LP_RAM106=1; unset C10LP_PREFER C10LP_RIM_RULE
make strict-db NEXTPNR_DIR=$N > $L/strictdb.log 2>&1 || { log "strict-db failed"; exit 1; }
log "after strict-db: $(bins)"
[ "$(bins)" = "build $WANT build-strict $WANT" ] || { log "binary not $WANT after strict-db"; exit 1; }
C10LP_STRICT=1 JOBS=8 python3 flow/sdecode.py build > $L/sdecode.log 2>&1 || { log "sdecode failed"; exit 1; }
log "sdecode: $(tail -1 $L/sdecode.log | cut -c1-120)"
FP=$(C10LP_STRICT=1 python3 -c "import sys;sys.path[:0]=['lib'];import tablefp as T;print(T.fingerprint())")
FPF=$(python3 -c "import json;print(json.load(open('out/chipdb-strict.bba.fp'))['tables'])")
log "tables $FP .fp $FPF chipdb $(sha256sum $N/build-strict/share/himbaechel/c10lp/chipdb-10CL016.bin | cut -c1-16); git status $(git status --porcelain | wc -l) lines"
[ "$FP" = "$FPF" ] || { log "fingerprint mismatch"; exit 1; }
log "setup done"; touch $W/uv106-run/setup.done
