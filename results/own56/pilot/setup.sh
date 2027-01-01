#!/bin/bash
# #56 own-position probes (Tycho 1 Jan ~14:15): fresh worktree c10lp-own56 at master 86261969 (entry56 files = 0b55829's full entry,
# 13,042 switches; checked by sha), copy.txt inputs, private NEXTPNR_DIR (cp -a of ../nextpnr without build-strict, as r3-288),
# sdecode with C10LP_GOALD=1 C10LP_ENTRY56=1.
set -u; W=/home/kalle/claude-c10lp-workdir; D=$W/own56-run; L=$D/logs; C=$W/c10lp-own56; NP=$W/nextpnr-own56
log() { echo "$(date '+%F %T') $*" >> $L/setup.log; }
for d in $C $NP; do [ -e $d ] && { log "$d exists: STOP"; exit 1; }; done
git -C $W/c10lp worktree add -q --detach $C 86261969 || { log "worktree add failed"; exit 1; }
n=0; while read f; do [ -e $C/$f ] && continue; [ -e $W/c10lp/$f ] || continue; mkdir -p $C/$(dirname $f); cp -p $W/c10lp/$f $C/$f && n=$((n+1)); done < $W/fill-run/copy.txt
mkdir -p $NP; for e in $W/nextpnr/* $W/nextpnr/.[!.]*; do [ "$(basename $e)" = build-strict ] && continue; [ -e "$e" ] && cp -a "$e" $NP/; done
export NEXTPNR_DIR=$NP C10LP_GOALD=1 C10LP_ENTRY56=1; unset C10LP_PREFER C10LP_RIM_RULE
cs=$(sha256sum $C/out/entry56_codes.json | cut -c1-12); ks=$(sha256sum $C/out/entry56_keys.json | cut -c1-12)
log "worktree $(git -C $C rev-parse --short HEAD), $n inputs; entry56 codes $cs keys $ks; git status $(git -C $C status --porcelain | wc -l) lines; NEXTPNR_DIR $NP ($(du -sh $NP | cut -f1))"
[ "$cs/$ks" = "2063064ba4d2/405b8f1ff6ff" ] || { log "STOP: entry56 files not 0b55829's"; exit 1; }
( cd $C && JOBS=8 python3 flow/sdecode.py build > $L/sdecode.log 2>&1 ) || { log "STOP: sdecode failed"; exit 1; }
log "sdecode (ENTRY56=1): $(tail -1 $L/sdecode.log | cut -c1-100)"
log "setup done"; touch $D/setup.done
