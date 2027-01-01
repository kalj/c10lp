#!/bin/bash
# rel179 (Tycho 1 Jan ~15:05): the 179 "unprobed" of results/own56/released403.json (includes LE_BUFFER_X24_Y4_N0_I16->C4_X23_Y5_N0_I6, rel64's
# 1-control switch, other control nets by the new seed) + the #60 control; same worktree as rel64 (c10lp-rel64, master 86261969, default table,
# sdecode already built there, nextpnr-rel64), plus C10LP_FUZZ_ROUTED_FILE; tiersample --farspan 4 --keys 181 --builds 10 --controls 4
# --workers 8 --pack 5 --seed 107201. check.py after; any contradiction -> CONTRADICTED line in driver.log (relay to Tycho at once).
set -u; W=/home/kalle/claude-c10lp-workdir; D=$W/rel179-run; L=$D/logs; C=$W/c10lp-rel64; NP=$W/nextpnr-rel64
log() { echo "$(date '+%F %T') $*" >> $L/driver.log; }
export NEXTPNR_DIR=$NP C10LP_GOALD=1 C10LP_FUZZ_ROUTED_FILE=$W/bprobe-run/routed_hops.json; unset C10LP_PREFER C10LP_RIM_RULE C10LP_ENTRY56 C10LP_FUZZ_TRANSLATE
[ -e $C/out/rel179_builds ] && { log "builds dir exists: STOP"; exit 1; }
log "worktree $(git -C $C rev-parse --short HEAD), git status $(git -C $C status --porcelain | wc -l) lines; routed file $(sha256sum $C10LP_FUZZ_ROUTED_FILE | cut -c1-16)"
mkdir -p $C/out/rel179_builds
( cd $C && C10LP_FUZZ=$C/out/rel179_builds timeout 7200 /usr/bin/time -v -o $L/probe.time python3 -u mapping/tiersample.py --farspan 4 --hops $D/hops180.json --keys 180 --builds 10 --controls 4 --workers 8 --pack 5 --seed 107201 --out out/rel179.json > $L/probe.log 2>&1 ); log "tiersample rc=$? $(find $C/out/rel179_builds -name '*.rbf' | wc -l) builds"
cp -p $C/out/rel179.json $D/ 2>/dev/null && { r=$(python3 $W/own56-run/check.py $D/rel179.json); log "CHECK: $r"; k=$(echo "$r" | awk '{print $4}'); [ "$k" != 0 ] && log "CONTRADICTED: $r"; }
log "driver finished"; touch $D/done
