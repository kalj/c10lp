#!/bin/bash
# #74 C4 Y0 replication (coordinator 30 Dec 20:15/20:25): the 1,466 C4 Y0 switches without a counted verdict (489 far
# flags + 1 possible extra cell first, then far side not measured / undecided, too few honoured, no path), fresh seeds,
# DECISIONS bar: >= 12 honoured builds and 6 controls. Worktree c10lp-brepl at research/74-ctl8 6c98331 (master 6cb108a
# + --controls cap 8). --builds 16 --controls 6 --pack 5, --pcodes (predicted codes), --far-seeded, planner edges from
# routed_hops.json. Streams start 3 min apart; a second set (runb) joins when the exact-hop forcing ends.
# HOLD, MemAvailable < 15 GB and STOP guards as bprobe-run/run.sh.
W=/home/kalle/claude-c10lp-workdir; C=$W/c10lp-brepl; D=$W/brepl; L=$D/logs; STREAMS=${STREAMS:-3}; TAG=${TAG:-r}
log() { echo "$(date '+%F %T') $*" >> $L/driver.log; }
memav() { awk '/MemAvailable/{print int($2/1048576)}' /proc/meminfo; }
export C10LP_GOALD=1; unset C10LP_PREFER C10LP_RIM_RULE C10LP_ENTRY56 C10LP_FUZZ_ALLSLOTS
[ -f $D/queue_run.txt ] || cp -p $D/queue.txt $D/queue_run.txt
log "$TAG start: $(wc -l < $D/queue_run.txt) batches left at $(cd $C && git log --oneline -1 | cut -c1-60), $STREAMS streams"
next() { ( flock 8; n=$(head -1 $D/queue_run.txt); [ -n "$n" ] && sed -i 1d $D/queue_run.txt; echo "$n" ) 8>$D/queue.lock; }
stream() { local s=$TAG$1
  while true; do
    [ -f $D/STOP ] && { log "$s: STOP"; break; }
    [ -f $W/HOLD ] && { log "$s: HOLD"; sleep 300; continue; }
    while [ $(memav) -lt 20 ]; do log "$s: waiting (MemAvailable < 20 GB)"; sleep 120; done
    local n=$(next); [ -z "$n" ] && break
    local seed=$((705100 + $(echo $n | cksum | cut -d" " -f1) % 100000))
    local A="--farspan 4 --hops $D/b_$n.json --pcodes $W/bprobe-run/pcodes.json --pcodes-only --far-seeded --keys 1000 --builds 16 --controls 6 --pack 5 --workers 5 --seed $seed --out out/brepl_$n.json"
    mkdir -p $C/out/brepl_builds/$n; rm -f $L/pg_$s
    ( cd $C && setsid nice -n 10 env C10LP_FUZZ=$C/out/brepl_builds/$n C10LP_FUZZ_ROUTED_FILE=$W/bprobe-run/routed_hops.json bash -c "echo \$\$ > $L/pg_$s; ulimit -v 12582912; exec timeout 21600 python3 -u mapping/tiersample.py $A" > $L/probe_$n.log 2>&1 ) &
    local t0=$(date +%s); sleep 3; local G=$(cat $L/pg_$s); log "$s $n start PGID $G seed $seed"
    while ps -eo pgid | grep -qx " *$G"; do sleep 20
      [ $(memav) -lt 15 ] && { log "$s: MemAvailable < 15 GB: stopping PGID $G ($n)"; kill -TERM -$G; }; done
    wait; log "$s $n done ($(( ($(date +%s) - t0) / 60 )) min): $(tail -1 $L/probe_$n.log | cut -c1-160)"
    if [ $(( $(date +%s) - t0 )) -lt 120 ]; then
      ( flock 8; echo $n >> $D/queue_run.txt ) 8>$D/queue.lock; log "$s: $n ended in under 2 min: requeued, stream stopped"; break; fi
  done; }
for s in $(seq 1 $STREAMS); do stream $s & sleep 180; done; wait
log "$TAG driver finished"; touch $D/$TAG.done
