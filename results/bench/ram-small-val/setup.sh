#!/bin/bash
# #106 RAMs of 16 to 256 words (Tycho 1 Jan 08:55): fresh worktree c10lp-rs106 at research/106-ram 81493d5 (copy.txt inputs, cp -p);
# nextpnr-rs106 = a copy of nextpnr-rc106 (binary d569b76f in build/ and build-strict/; uarch c10lp.cc unchanged e9893b6 -> 81493d5),
# uarch dir replaced by a real copy of the worktree's nextpnr/uarch. RAM tables as the comb run; strict-db; both binaries checked after it;
# sdecode; fingerprint. C10LP_GOALD=1 C10LP_RAM106=1.
set -u
W=/home/kalle/claude-c10lp-workdir; C=$W/c10lp-rs106; L=$W/rs106-run/logs; N=$W/nextpnr-rs106; WANT=d569b76fcc73a9ea
log() { echo "$(date '+%F %T') $*" >> $L/setup.log; }
bins() { echo "build $(sha256sum $N/build/nextpnr-himbaechel | cut -c1-16) build-strict $(sha256sum $N/build-strict/nextpnr-himbaechel | cut -c1-16)"; }
[ -e $C ] || git -C $W/c10lp worktree add -q --detach $C 81493d5 || { log "worktree add failed"; exit 1; }
cd $C; n=0; while read f; do [ -e $f ] && continue; [ -e $W/c10lp/$f ] || continue; mkdir -p $(dirname $f); cp -p $W/c10lp/$f $f && n=$((n+1)); done < $W/fill-run/copy.txt
log "worktree at $(git rev-parse --short HEAD), $n inputs"
if [ ! -e $N ]; then
  cp -rp $W/nextpnr-rc106 $N || { log "nextpnr copy failed"; exit 1; }
  diff -rq $C/nextpnr/uarch $N/himbaechel/uarch/c10lp > /dev/null || { log "uarch differs from the worktree's"; exit 1; }
fi
log "nextpnr-rs106: $(bins)"
[ "$(bins)" = "build $WANT build-strict $WANT" ] || { log "binary not $WANT"; exit 1; }
export NEXTPNR_DIR=$N C10LP_GOALD=1 C10LP_RAM106=1; unset C10LP_PREFER C10LP_RIM_RULE
D=$W/c10lp-results/results/bench/ram-in
C10LP_RAM106= python3 mapping/m9kramentry.py $D/x13_entry_candidates.json.gz $D/x25_entry_candidates.json.gz $D/x13_out_candidates.json.gz $D/x25_out_candidates.json.gz --switches $W/c10lp-bl5/out/strict_switches_goald.json > $L/entry.log 2>&1 || { log "m9kramentry failed"; exit 1; }
log "entry md5 $(md5sum out/entry106ram_codes.json out/m9kram_strict.json | cut -c1-8 | tr '\n' ' ')"
make strict-db NEXTPNR_DIR=$N > $L/strictdb.log 2>&1 || { log "strict-db failed"; exit 1; }
log "after strict-db: $(bins)"
[ "$(bins)" = "build $WANT build-strict $WANT" ] || { log "binary not $WANT after strict-db"; exit 1; }
C10LP_STRICT=1 JOBS=8 python3 flow/sdecode.py build > $L/sdecode.log 2>&1 || { log "sdecode failed"; exit 1; }
log "sdecode: $(tail -1 $L/sdecode.log | cut -c1-120)"
FP=$(C10LP_STRICT=1 python3 -c "import sys;sys.path[:0]=['lib'];import tablefp as T;print(T.fingerprint())")
FPF=$(python3 -c "import json;print(json.load(open('out/chipdb-strict.bba.fp'))['tables'])")
log "tables $FP .fp $FPF chipdb $(sha256sum $N/build-strict/share/himbaechel/c10lp/chipdb-10CL016.bin | cut -c1-16)"
[ "$FP" = "$FPF" ] || { log "fingerprint mismatch"; exit 1; }
log "setup done"; touch $W/rs106-run/setup.done
