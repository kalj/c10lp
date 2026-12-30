#!/bin/bash
# #74 (coordinator 30 Dec 22:3x): the 3 certified C4 Y0 switches to the DECISIONS bar (>= 12 honoured, 6 controls) as one batch
# with --controls 8 and --builds 32, fresh seed; otherwise as the replication (brepl/run.sh): c10lp-brepl at 6c98331,
# --pcodes --pcodes-only --far-seeded, planner edges from routed_hops.json. Guard: MemAvailable < 15 GB stops it.
W=/home/kalle/claude-c10lp-workdir; C=$W/c10lp-brepl; D=$W/cert3; L=$D/logs
log() { echo "$(date '+%F %T') $*" >> $L/driver.log; }
[ -f $W/HOLD ] && { log "HOLD: not started"; exit 0; }
export C10LP_GOALD=1; unset C10LP_PREFER C10LP_RIM_RULE C10LP_ENTRY56 C10LP_FUZZ_ALLSLOTS
A="--farspan 4 --hops $D/b_cert3.json --pcodes $W/bprobe-run/pcodes.json --pcodes-only --far-seeded --keys 1000 --builds 32 --controls 8 --pack 3 --workers 6 --seed 806100 --out out/cert3.json"
mkdir -p $C/out/cert3_builds
( cd $C && setsid nice -n 10 env C10LP_FUZZ=$C/out/cert3_builds C10LP_FUZZ_ROUTED_FILE=$W/bprobe-run/routed_hops.json bash -c "echo \$\$ > $L/pg; ulimit -v 12582912; exec timeout 10800 python3 -u mapping/tiersample.py $A" > $L/probe.log 2>&1 ) &
sleep 3; G=$(cat $L/pg); log "start PGID $G at $(cd $C && git log --oneline -1 | cut -c1-40)"
while ps -eo pgid | grep -qx " *$G"; do sleep 20
  [ $(awk '/MemAvailable/{print int($2/1048576)}' /proc/meminfo) -lt 15 ] && { log "MemAvailable < 15 GB: stopping PGID $G"; kill -TERM -$G; }; done
wait; log "done: $(tail -1 $L/probe.log | cut -c1-200)"; touch $D/done
