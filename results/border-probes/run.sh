#!/bin/bash
# border-probes (coordinator 2026-12-30 ~10:00): tiersample over the 14,716 border switches whose predicted code passed
# the corpus sweep with >= 3 uses (own77/bordval), in c10lp-bprobe (master 37ff8d6, default flags) with a LOCAL patch of
# mapping/tiersample.py (research/74-pcodes 4d7b2f2): --pcodes (test the predicted absolute code) and --far-seeded (a seeded wrong code in every far
# batch). Far-span mode (every destination is a C4 / R4 long wire): --farspan 4 --hops, --builds 8 --controls 2
# --pack 5 (controls 3 after the pilot: 7 of 30 had one usable control), planner edges: corpus-routed hops
# (C10LP_FUZZ_ROUTED_FILE; without them the pilot reached 1 of 31), batches of 200; rules smallest first (r4x0, c4y1, c4y0), STREAMS parallel streams pulling batches from one
# queue. A verdict counts with >= 6 honoured builds (report). Guards: HOLD, MemAvailable < 15 GB stops a batch,
# STOP file ends after running batches. Builds stay in out/bprobe_builds (never pushed).
W=/home/kalle/claude-c10lp-workdir; C=$W/c10lp-bprobe; D=$W/bprobe-run; L=$D/logs; STREAMS=${STREAMS:-6}
log() { echo "$(date '+%F %T') $*" >> $L/driver.log; }
memav() { awk '/MemAvailable/{print int($2/1048576)}' /proc/meminfo; }
export C10LP_GOALD=1; unset C10LP_PREFER C10LP_RIM_RULE C10LP_ENTRY56
python3 - <<PY
import json
l = json.load(open("$D/lists.json")); q = []
for r in ("r4x0", "c4y1", "c4y0"):
    for i in range(0, len(l[r]), 200):
        n = f"{r}_{i // 200}"; json.dump(l[r][i:i + 200], open(f"$D/b_{n}.json", "w")); q.append(n)
open("$D/queue.txt", "w").write("\n".join(q) + "\n")
PY
log "start: $(wc -l < $D/queue.txt) batches, $STREAMS streams"
next() { ( flock 8; n=$(head -1 $D/queue.txt); [ -n "$n" ] && sed -i 1d $D/queue.txt; echo "$n" ) 8>$D/queue.lock; }
stream() { local s=$1
  while true; do
    [ -f $D/STOP ] && { log "s$s: STOP"; break; }
    [ -f $W/HOLD ] && { log "s$s: HOLD"; sleep 300; continue; }
    local n=$(next); [ -z "$n" ] && break
    local seed=$((305100 + $(echo $n | cksum | cut -d" " -f1) % 100000))
    local A="--farspan 4 --hops $D/b_$n.json --pcodes $D/pcodes.json --pcodes-only --far-seeded --keys 1000 --builds 8 --controls 3 --pack 5 --workers 5 --seed $seed --out out/bprobe_$n.json"
    mkdir -p $C/out/bprobe_builds/$n; rm -f $L/pg_$s
    ( cd $C && setsid nice -n 10 env C10LP_FUZZ=$C/out/bprobe_builds/$n C10LP_FUZZ_ROUTED_FILE=$D/routed_hops.json bash -c "echo \$\$ > $L/pg_$s; ulimit -v 12582912; exec timeout 10800 python3 -u mapping/tiersample.py $A" > $L/probe_$n.log 2>&1 ) &
    local t0=$(date +%s); sleep 3; local G=$(cat $L/pg_$s); log "s$s $n start PGID $G seed $seed"
    while ps -eo pgid | grep -qx " *$G"; do sleep 20
      [ $(memav) -lt 15 ] && { log "s$s: MemAvailable < 15 GB: stopping PGID $G ($n)"; kill -TERM -$G; }; done
    wait; log "s$s $n done ($(( ($(date +%s) - t0) / 60 )) min): $(tail -1 $L/probe_$n.log | cut -c1-160)"
    [ $(( $(date +%s) - t0 )) -lt 120 ] && { log "s$s: $n ended in under 2 min: stream stopped"; break; }
  done; }
for s in $(seq 1 $STREAMS); do stream $s & sleep 30; done; wait
log "driver finished"; touch $D/all.done
