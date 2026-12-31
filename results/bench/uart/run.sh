#!/bin/bash
# #96 UART benchmark, part A (Tycho 31 Dec): 10 builds of uart_loop, one placement box each (C10LP_REGIONS), everything
# else default: c10lp-bench at 4bb6da5, C10LP_GOALD=1, nextpnr-bench (placer-region patch), C10LP_R1_MAXARCS=600.
# Each build has its own top name (uart_loop_bN) so they run side by side. Stop: a certified design whose Quartus
# cross-check isn't identical (core bits differing other than the RCF-mode bit), MemAvailable < 10 GB, HOLD, or STOP.
set -u
W=/home/kalle/claude-c10lp-workdir; D=$W/bench-run; L=$D/logs; WT=$W/c10lp-bench
log() { echo "$(date '+%F %T') $*" >> $L/driver.log; }
memav() { awk '/MemAvailable/{print int($2/1048576)}' /proc/meminfo; }
[ -f $W/HOLD ] && { log "HOLD: not starting"; exit 1; }
PIDS=""
for b in $(python3 -c "import json; print(' '.join(x['build'] + ':' + x['box'] for x in json.load(open('$D/boxes.json'))))"); do
  n=${b%%:*}; box=${b#*:}; top=uart_loop_$n
  sed "s/^module uart_loop(/module $top(/" $D/uart/uart_bench.v > $WT/out/$top.v
  setsid bash -c "cd $WT && exec env C10LP_GOALD=1 NEXTPNR_DIR=$W/nextpnr-bench C10LP_R1_MAXARCS=600 C10LP_REGIONS=$box \
    /usr/bin/time -f 'wall %e s, max RSS %M KB' timeout 7200 python3 -u flow/design.py out/$top.v $top --strict" > $D/builds/$n.log 2>&1 &
  PIDS="$PIDS $!"; log "start $n box $box pgid $!"
  sleep 5
done
while true; do
  alive=0; for p in $PIDS; do kill -0 $p 2>/dev/null && alive=1; done; [ $alive = 0 ] && break
  sleep 20
  bad=$(grep -l 'certified by construction' $D/builds/b*.log 2>/dev/null | xargs -r grep -L 'all checks PASS' | xargs -r grep -l 'core bits differing' | xargs -r grep -L 'core bits differing 1 |' )
  [ -n "$bad" ] && { log "CERTIFIED BUT NOT IDENTICAL: $bad: stopping everything"; for p in $PIDS; do kill -TERM -$p 2>/dev/null; done; touch $D/FALSE; break; }
  m=$(memav); [ $m -lt 10 ] && { log "MemAvailable $m GB: stopping"; for p in $PIDS; do kill -TERM -$p 2>/dev/null; done; break; }
  [ -f $W/HOLD ] && { log "HOLD: stopping"; for p in $PIDS; do kill -TERM -$p 2>/dev/null; done; break; }
  [ -f $D/STOP ] && { log "STOP: stopping"; for p in $PIDS; do kill -TERM -$p 2>/dev/null; done; rm -f $D/STOP; break; }
done
for f in $D/builds/b[0-9]*.log; do log "$(basename $f .log): $(grep -E 'all checks PASS|^FAILED|STRICT:|REFUSED' $f | tail -1 | cut -c1-200) | $(tail -1 $f)"; done
log "driver finished"; touch $D/all.done
