#!/bin/bash
# osel step, full hop sets (tags <t>p: every hop of the row, osel stripped from LE_BUFFER only; Tycho 31 Dec): LE_BUFFER -> C4 hops of Y0 (le_r0), row 1, rows 15/20, rows 26-28 with the source LE's own osel /
# osel2 cells taken out of the code (oselstrip.py, done before this driver: codes_<tag>o_X*), then edgechk3 -> farBe_o ->
# review3e -> entry3e -> muxrule on tag <tag>o.  Waits while MemAvailable < 15 GB; stops on HOLD.
set -u
D=/home/kalle/claude-c10lp-workdir/edgec4; L=$D/logs/osel2.log; W=/home/kalle/claude-c10lp-workdir
export C10LP_GOALD=1
log() { echo "$(date '+%F %T') $*" >> $L; }
memwait() { while [ $(awk '/MemAvailable/{print int($2/1048576)}' /proc/meminfo) -lt 15 ]; do sleep 60; done; [ -f $W/HOLD ] && { log "HOLD: stop"; exit 1; }; }
step() { local t=$1 name=$2; shift 2; memwait; log "$t start $name"; "$@" >> $D/logs/osel2_${t}_$name.log 2>&1; local rc=$?; log "$t $name rc=$rc: $(tail -1 $D/logs/osel2_${t}_$name.log | cut -c1-150)"; [ $rc = 0 ] || { log " STOP"; exit 1; }; }
cd $D
for t in le_r0p r1p r15_20p r26_28p; do
  export EDGE_TAG=$t
  step $t chk3 nice python3 -u edgechk3.py $D/chk3_$t 8
  step $t farB nice python3 -u farBe_o.py $D/farB_$t.json 6
  step $t unc nice python3 -u review3e.py $D/unc_$t.json 8
  step $t entry nice python3 -u entry3e.py $D/entry_candidates_$t.json.gz
  step $t mux nice python3 -u muxrule.py $D/entry_candidates_$t.json.gz $D/entry_candidates_${t}_mux.json.gz
done
log " all done"; touch $D/osel2.done
