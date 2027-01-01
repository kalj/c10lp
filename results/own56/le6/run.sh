#!/bin/bash
# Kepler's review via Tycho (1 Jan ~14:20): re-probe LE_BUFFER_X32_Y6_N0_I22->R4_X28_Y6_N0_I33 and LE_BUFFER_X32_Y21_N0_I20->R4_X28_Y21_N0_I31
# (r3-284 chunk03: "possible extra cell", no usable control) + 4 LE X32 -> R4 X28 switches with codes in the entry, with the pre-cut entry56
# (results/r3-282, as r3-284/288). Fresh worktree c10lp-le56 at master 86261969; tiersample --farspan 4 --hops hops6.json --keys 6
# --builds 12 --controls 8 --workers 8 --pack 1 --seed 106101 (>= 4 usable controls wanted: 8 asked, the cap).
set -u; W=/home/kalle/claude-c10lp-workdir; D=$W/le56-run; L=$D/logs; C=$W/c10lp-le56; NP=$W/nextpnr-le56; RS=$W/c10lp-results
log() { echo "$(date '+%F %T') $*" >> $L/driver.log; }
for d in $C $NP; do [ -e $d ] && { log "$d exists: STOP"; exit 1; }; done
git -C $W/c10lp worktree add -q --detach $C 86261969 || exit 1
n=0; while read f; do [ -e $C/$f ] && continue; [ -e $W/c10lp/$f ] || continue; mkdir -p $C/$(dirname $f); cp -p $W/c10lp/$f $C/$f && n=$((n+1)); done < $W/fill-run/copy.txt
for w in codes keys; do git -C $RS show origin/results:results/r3-282/entry56_$w.json.gz | gzip -dc > $C/out/entry56_$w.json; done
mkdir -p $NP; for e in $W/nextpnr/* $W/nextpnr/.[!.]*; do [ "$(basename $e)" = build-strict ] && continue; [ -e "$e" ] && cp -a "$e" $NP/; done
export NEXTPNR_DIR=$NP C10LP_GOALD=1 C10LP_ENTRY56=1; unset C10LP_PREFER C10LP_RIM_RULE
cs=$(sha256sum $C/out/entry56_codes.json | cut -c1-8); ks=$(sha256sum $C/out/entry56_keys.json | cut -c1-8)
log "worktree $(git -C $C rev-parse --short HEAD), $n inputs; entry56 (r3-282) codes $cs keys $ks; git status $(git -C $C status --porcelain | wc -l) lines (entry files replaced)"
[ "$cs/$ks" = "2bfa640b/297eb598" ] || { log "STOP: entry56 not r3-282's"; exit 1; }
( cd $C && JOBS=8 python3 flow/sdecode.py build > $L/sdecode.log 2>&1 ) || { log "STOP: sdecode failed"; exit 1; }
log "sdecode: $(tail -1 $L/sdecode.log | cut -c1-90)"
mkdir -p $C/out/le56_builds
( cd $C && C10LP_FUZZ=$C/out/le56_builds timeout 7200 /usr/bin/time -v -o $L/probe.time python3 -u mapping/tiersample.py --farspan 4 --hops $D/hops6.json --keys 6 --builds 12 --controls 8 --workers 8 --pack 1 --seed 106101 --out out/le56.json > $L/probe.log 2>&1 ); log "tiersample rc=$?"
cp -p $C/out/le56.json $D/ 2>/dev/null; log "driver finished"; touch $D/done
