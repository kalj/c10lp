#!/bin/bash
# X13_Y11 old vs new entry (Tycho 1 Jan 07:40): 100 X13_Y11-only 9-bit RAM designs (x13cmp.py: the first 100 seeds >= 845000 that romval
# puts at X13_Y11), the same seeds with the pushed X13 entry (c10lp-x13o) and with c5x13's (c10lp-x13n), both at once, --jobs 7 each.
# Waits for logs_n/setup.done. A certified DIFFERENT design is reported, not stopped (the log keeps it). Ends with cmp.done.
W=/home/kalle/claude-c10lp-workdir; R=$W/rc106-run/cmp
log() { echo "$(date '+%F %T') $*" >> $R/cmp.log; }
while [ ! -e $R/logs_n/setup.done ]; do [ -e $R/logs_n/setup.log ] && grep -q "failed\|mismatch" $R/logs_n/setup.log && { log "new setup failed"; touch $W/rc106-run/cmp.done; exit 1; }; sleep 20; done
[ -e $R/logs_o/setup.done ] || { log "old setup not done"; touch $W/rc106-run/cmp.done; exit 1; }
for t in o n; do
  ( cd $W/c10lp-x13$t && export NEXTPNR_DIR=$W/nextpnr-x13$t C10LP_GOALD=1 C10LP_RAM106=1 RV_RAM=1 RV_RES=out/x13cmp_$t.json && unset C10LP_PREFER C10LP_RIM_RULE RV_COMB RV_NARROW RV_SHALLOW RV_PARTIAL
    [ -e out/x13cmp_$t.json ] && { echo "exists"; exit 1; }
    timeout 14400 python3 -u $R/x13cmp.py 100 845000 7 ) > $R/x13cmp_$t.log 2>&1 &
  log "started $t (pid $!)"
done
wait
log "old: $(tail -1 $R/x13cmp_o.log | cut -c1-200)"
log "new: $(tail -1 $R/x13cmp_n.log | cut -c1-200)"
touch $W/rc106-run/cmp.done
