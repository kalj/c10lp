#!/bin/bash
# exact-hop forcing (coordinator 30 Dec 20:00, issue 77): tiersample --hops over the 1,060 never-routed certified hops
# (results/exists/never_routed.json.gz) + the 39 never-honoured negatives the re-forces never saw, each forced on its own
# planned path (far-span mode, model codes, seeded control); route records kept, so hops_all picks them up.
# --builds 6 --controls 2 --pack 5; planner edges from the routed-hops file; worktree c10lp-bprobe2 (master 6cb108a).
# run2 (20:10): first run gave "no path" for all: 1,051 of the 1,099 hops start at LE slots 26/27 or 30/31, which the
# planner leaves out unless C10LP_FUZZ_ALLSLOTS=1 (that is also why they were never routed). Now with it; 6 streams.
# HOLD, MemAvailable < 15 GB and STOP guards as bprobe-run/run.sh.
W=/home/kalle/claude-c10lp-workdir; C=$W/c10lp-bprobe2; D=$W/exforce; L=$D/logs; STREAMS=6
log() { echo "$(date '+%F %T') $*" >> $L/driver2.log; }
memav() { awk '/MemAvailable/{print int($2/1048576)}' /proc/meminfo; }
export C10LP_GOALD=1 C10LP_FUZZ_ALLSLOTS=1; unset C10LP_PREFER C10LP_RIM_RULE C10LP_ENTRY56
cp -p $D/queue.txt $D/queue_run2.txt
log "start: $(wc -l < $D/queue_run2.txt) batches at $(cd $C && git log --oneline -1 | cut -c1-60), $STREAMS streams"
next() { ( flock 8; n=$(head -1 $D/queue_run2.txt); [ -n "$n" ] && sed -i 1d $D/queue_run2.txt; echo "$n" ) 8>$D/queue.lock; }
stream() { local s=$1
  while true; do
    [ -f $D/STOP ] && { log "x$s: STOP"; break; }
    [ -f $W/HOLD ] && { log "x$s: HOLD"; sleep 300; continue; }
    while [ $(memav) -lt 20 ]; do log "x$s: waiting (MemAvailable < 20 GB)"; sleep 120; done
    local n=$(next); [ -z "$n" ] && break
    local seed=$((505100 + $(echo $n | cksum | cut -d" " -f1) % 100000))
    local A="--farspan 4 --hops $D/b_$n.json --far-seeded --keys 1000 --builds 6 --controls 2 --pack 5 --workers 5 --seed $seed --out out/exforce2_$n.json"
    mkdir -p $C/out/exforce2_builds/$n; rm -f $L/pg_$s
    ( cd $C && setsid nice -n 10 env C10LP_FUZZ=$C/out/exforce2_builds/$n C10LP_FUZZ_ROUTED_FILE=$W/bprobe-run/routed_hops.json bash -c "echo \$\$ > $L/pg_$s; ulimit -v 12582912; exec timeout 10800 python3 -u mapping/tiersample.py $A" > $L/probe2_$n.log 2>&1 ) &
    local t0=$(date +%s); sleep 3; local G=$(cat $L/pg_$s); log "x$s $n start PGID $G seed $seed"
    while ps -eo pgid | grep -qx " *$G"; do sleep 20
      [ $(memav) -lt 15 ] && { log "x$s: MemAvailable < 15 GB: stopping PGID $G ($n)"; kill -TERM -$G; }; done
    wait; log "x$s $n done ($(( ($(date +%s) - t0) / 60 )) min): $(tail -1 $L/probe2_$n.log | cut -c1-160)"
    [ $(( $(date +%s) - t0 )) -lt 120 ] && { log "x$s: $n ended in under 2 min: stream stopped"; break; }
  done; }
for s in $(seq 1 $STREAMS); do stream $s & sleep 30; done; wait
log "driver finished"; touch $D/all.done
