#!/bin/bash
# r3-303 probe part (coordinator 2026-12-29 ~23:50; replaces part 2b): tiersample over the 4,322 not-yet-proven PREFER
# switches (prefer303.json minus new303.json), in c10lp-r3-303 (a9642aa, RIM_RULE=0 tables), nice 10, two streams:
#   far:  long-wire switches (3,263): --farspan 4 --hops     near: in-LAB switches (1,059): --near
# batches of 200 keys, --builds 8 --controls 2 --pack 5 --workers 5 each, until 07:15. Builds (bitstreams) stay in
# out/probe303_builds (never pushed). A verdict counts with >= 6 honoured builds (checked in the report).
# Guard: a stream is stopped when MemAvailable < 15 GB.
W=/home/kalle/claude-c10lp-workdir; C=$W/c10lp-r3-303; D=$W/r3-303-run; L=$D/logs
log() { echo "$(date '+%F %T') $*" >> $L/probe.log; }
memav() { awk '/MemAvailable/{print int($2/1048576)}' /proc/meminfo; }
export C10LP_GOALD=1 C10LP_RIM_RULE=0 C10LP_PREFER=$D/prefer303.json; unset C10LP_ENTRY56   # same env as the worktree's sdecode build (its fingerprint includes PREFER)
END=$(date -d '07:15' +%s); [ $END -lt $(date +%s) ] && END=$((END+86400))
stream() { local kind=$1 b=0
  local N=$(python3 -c "import json;print(len(json.load(open('$D/probe303_lists.json'))['$kind']))")
  while [ $((b*200)) -lt $N ]; do
    local left=$(( END - $(date +%s) )); [ $left -lt 1800 ] && { log "$kind: less than 30 min left, stop before batch $b"; break; }
    [ -f $W/HOLD ] && { log "$kind: HOLD"; sleep 300; continue; }
    python3 -c "import json;l=json.load(open('$D/probe303_lists.json'))['$kind'][$((b*200)):$(((b+1)*200))];json.dump(l,open('$D/p303_${kind}_$b.json','w'))"
    if [ $kind = far ]; then M="--farspan 4 --hops $D/p303_far_$b.json"; else M="--near $D/p303_near_$b.json"; fi
    A="$M --keys 200 --builds 8 --controls 2 --pack 5 --workers 5 --seed $((303000+b)) --out out/probe303_${kind}_$b.json"
    mkdir -p $C/out/probe303_builds/${kind}_$b; rm -f $L/pg_${kind}
    ( cd $C && setsid nice -n 10 env C10LP_FUZZ=$C/out/probe303_builds/${kind}_$b bash -c "echo \$\$ > $L/pg_${kind}; ulimit -v 12582912; exec timeout $left python3 -u mapping/tiersample.py $A" > $L/probe_${kind}_$b.log 2>&1 ) &
    local t0=$(date +%s); sleep 3; local G=$(cat $L/pg_${kind}); log "$kind batch $b start PGID $G: $A"
    while ps -eo pgid | grep -qx " *$G"; do sleep 20
      if [ $(memav) -lt 15 ]; then log "$kind: MemAvailable < 15 GB: stopping PGID $G"; kill -TERM -$G; fi; done
    wait; log "$kind batch $b done: $(tail -1 $L/probe_${kind}_$b.log | cut -c1-200)"
    [ $(( $(date +%s) - t0 )) -lt 120 ] && { log "$kind: batch $b ended in under 2 min: stream stopped"; break; }
    b=$((b+1)); done; }
log "probe303 start: far $(python3 -c "import json;print(len(json.load(open('$D/probe303_lists.json'))['far']))"), near $(python3 -c "import json;print(len(json.load(open('$D/probe303_lists.json'))['near']))") until 07:15"
stream far & stream near & wait
log "probe303 finished"; touch $D/probe.done
