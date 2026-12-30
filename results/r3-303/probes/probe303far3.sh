#!/bin/bash
# third far stream (04:53): replaces probe303.sh's far stream (stopped so it does not rerun far2's batches 12-16):
# waits for batch 9 (PGID 2062935) to end, then runs batches 10, 11; same settings; stops at 06:45, HOLD or a taken batch.
W=/home/kalle/claude-c10lp-workdir; C=$W/c10lp-r3-303; D=$W/r3-303-run; L=$D/logs
log() { echo "$(date '+%F %T') $*" >> $L/probe.log; }
memav() { awk '/MemAvailable/{print int($2/1048576)}' /proc/meminfo; }
export C10LP_GOALD=1 C10LP_RIM_RULE=0 C10LP_PREFER=$D/prefer303.json; unset C10LP_ENTRY56
END=$(date -d '07:15' +%s); [ $END -lt $(date +%s) ] && END=$((END+86400))
kind=far
while ps -eo pgid | grep -qx " *2062935"; do sleep 20; [ $(memav) -lt 15 ] && { log "far3: MemAvailable < 15 GB: stopping PGID 2062935"; kill -TERM -2062935; }; done
log "far batch 9 done: $(tail -1 $L/probe_far_9.log | cut -c1-200)"
for b in 10 11; do
  left=$(( END - $(date +%s) )); [ $left -lt 1800 ] && { log "far3: less than 30 min left, stop before batch $b"; break; }
  [ -f $W/HOLD ] && { log "far3: HOLD, stop"; break; }
  [ -e $L/probe_far_$b.log ] && { log "far3: batch $b already taken, stop"; break; }
  python3 -c "import json;l=json.load(open('$D/probe303_lists.json'))['far'][$((b*200)):$(((b+1)*200))];json.dump(l,open('$D/p303_far_$b.json','w'))"
  A="--farspan 4 --hops $D/p303_far_$b.json --keys 200 --builds 8 --controls 2 --pack 5 --workers 5 --seed $((303000+b)) --out out/probe303_far_$b.json"
  mkdir -p $C/out/probe303_builds/far_$b; rm -f $L/pg_far3
  ( cd $C && setsid nice -n 10 env C10LP_FUZZ=$C/out/probe303_builds/far_$b bash -c "echo \$\$ > $L/pg_far3; ulimit -v 12582912; exec timeout $left python3 -u mapping/tiersample.py $A" > $L/probe_far_$b.log 2>&1 ) &
  t0=$(date +%s); sleep 3; G=$(cat $L/pg_far3); log "far3 batch $b start PGID $G: $A"
  while ps -eo pgid | grep -qx " *$G"; do sleep 20
    if [ $(memav) -lt 15 ]; then log "far3: MemAvailable < 15 GB: stopping PGID $G"; kill -TERM -$G; fi; done
  wait; log "far batch $b done: $(tail -1 $L/probe_far_$b.log | cut -c1-200)"
  [ $(( $(date +%s) - t0 )) -lt 120 ] && { log "far3: batch $b ended in under 2 min: stream stopped"; break; }
done
log "far3 finished"
