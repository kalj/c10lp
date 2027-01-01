#!/bin/bash
# #56 own56 pilot (Tycho 1 Jan ~14:15): 20 random "first" targets (seed 5602) + the #60 control R4_X5_Y14_N0_I28->C4_X6_Y10_N0_I20, as r3-288:
# tiersample --farspan 4 --builds 10 --workers 8 --pack 5, new seed 107001, --controls 4 (Tycho: >= 2 usable controls each where possible).
set -u; W=/home/kalle/claude-c10lp-workdir; D=$W/own56-run; L=$D/logs; C=$W/c10lp-own56
log() { echo "$(date '+%F %T') $*" >> $L/driver.log; }
export NEXTPNR_DIR=$W/nextpnr-own56 C10LP_GOALD=1 C10LP_ENTRY56=1; unset C10LP_PREFER C10LP_RIM_RULE C10LP_FUZZ_ROUTED_FILE C10LP_FUZZ_TRANSLATE
mkdir -p $C/out/own56_pilot_builds; log "pilot start"
( cd $C && C10LP_FUZZ=$C/out/own56_pilot_builds timeout 1200 /usr/bin/time -v -o $L/pilot.time python3 -u mapping/tiersample.py --farspan 4 --hops $D/pilot.json --keys 21 --builds 10 --controls 4 --workers 8 --pack 5 --seed 107001 --out out/own56_pilot.json > $L/pilot.log 2>&1 ); log "pilot rc=$? $(find $C/out/own56_pilot_builds -name '*.rbf' | wc -l) builds"
cp -p $C/out/own56_pilot.json $D/ 2>/dev/null; touch $D/pilot.done
