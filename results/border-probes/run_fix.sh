#!/bin/bash
# border probes at the planner-fix commit (coordinator 13:10/13:15: master 987ab0e; worktree c10lp-bprobe2 at master
# 6cb108a, which contains 987ab0e and the --pcodes options of 4d7b2f2; sdecode rebuilt). The 5 C4 Y0 batches moved out of
# queue.txt at 14:45 (c4y0_45..49, X4-X7 heavy), run in full with the same arguments and seeds as the main run.
# 3 streams; HOLD, MemAvailable < 15 GB and STOP guards as run.sh. Outputs: c10lp-bprobe2/out/bprobe_<n>.json.
W=/home/kalle/claude-c10lp-workdir; C=$W/c10lp-bprobe2; D=$W/bprobe-run; L=$D/logs; STREAMS=3
log() { echo "$(date '+%F %T') $*" >> $L/fix_driver.log; }
memav() { awk '/MemAvailable/{print int($2/1048576)}' /proc/meminfo; }
export C10LP_GOALD=1; unset C10LP_PREFER C10LP_RIM_RULE C10LP_ENTRY56
printf "c4y0_45\nc4y0_46\nc4y0_47\nc4y0_48\nc4y0_49\n" > $D/queue_fix.txt
log "start: 5 batches at $(cd $C && git log --oneline -1 | cut -c1-60), $STREAMS streams"
next() { ( flock 8; n=$(head -1 $D/queue_fix.txt); [ -n "$n" ] && sed -i 1d $D/queue_fix.txt; echo "$n" ) 8>$D/queue_fix.lock; }
stream() { local s=$1
  while true; do
    [ -f $D/STOP ] && { log "f$s: STOP"; break; }
    [ -f $W/HOLD ] && { log "f$s: HOLD"; sleep 300; continue; }
    while [ $(memav) -lt 20 ]; do log "f$s: waiting (MemAvailable < 20 GB)"; sleep 120; done
    local n=$(next); [ -z "$n" ] && break
    local seed=$((305100 + $(echo $n | cksum | cut -d" " -f1) % 100000))
    local A="--farspan 4 --hops $D/b_$n.json --pcodes $D/pcodes.json --pcodes-only --far-seeded --keys 1000 --builds 8 --controls 3 --pack 5 --workers 5 --seed $seed --out out/bprobe_$n.json"
    mkdir -p $C/out/bprobe_builds/$n; rm -f $L/pgf_$s
    ( cd $C && setsid nice -n 10 env C10LP_FUZZ=$C/out/bprobe_builds/$n C10LP_FUZZ_ROUTED_FILE=$D/routed_hops.json bash -c "echo \$\$ > $L/pgf_$s; ulimit -v 12582912; exec timeout 10800 python3 -u mapping/tiersample.py $A" > $L/probe_fix_$n.log 2>&1 ) &
    local t0=$(date +%s); sleep 3; local G=$(cat $L/pgf_$s); log "f$s $n start PGID $G seed $seed"
    while ps -eo pgid | grep -qx " *$G"; do sleep 20
      [ $(memav) -lt 15 ] && { log "f$s: MemAvailable < 15 GB: stopping PGID $G ($n)"; kill -TERM -$G; }; done
    wait; log "f$s $n done ($(( ($(date +%s) - t0) / 60 )) min): $(tail -1 $L/probe_fix_$n.log | cut -c1-160)"
    [ $(( $(date +%s) - t0 )) -lt 120 ] && { log "f$s: $n ended in under 2 min: stream stopped"; break; }
  done; }
for s in $(seq 1 $STREAMS); do stream $s & sleep 30; done; wait
log "fix driver finished"; touch $D/fix.done
