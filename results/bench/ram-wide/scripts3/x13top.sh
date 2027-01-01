#!/bin/bash
# X13 output top-up (Tycho 1 Jan ~13:30, task 1): rampw4 = 500 builds at X13 Y1,Y2,Y5,Y6,Y7 (seeds 20100-20199, routes wE/wF), then the
# o36b chain with wE/wF added -> chain/o36c (codes, own, check, entry for all; pool for X13 only). Goal: an "in" output for X13_Y9 bit 17,
# X13_Y10 bit 14, X13_Y11 bit 13. Stops at rw106-run/STOP.
W=/home/kalle/claude-c10lp-workdir; R=$W/ram106-run; P=$W/rw106-run; O=$P/chain/o36c; L=$O/logs
log() { echo "$(date '+%F %T') $*" >> $L/o36c.log; }
log "builds start"
cd $W/c10lp-rw106 && NPAR=16 timeout 7200 python3 -u $P/rampw4.py run 0 500 > $P/logs/pw4_run.log 2>&1
log "builds: $(tail -1 $P/logs/pw4_run.log); wE $(ls $P/routes/wE | wc -l), wF $(ls $P/routes/wF | wc -l)"
[ -e $P/STOP ] && { log "STOP"; touch $O/o36c.done; exit 1; }
cd $R && M9KC_ROUTES=$R/routes/A:$R/routes/gA:$R/routes/fA:$P/routes/wA:$P/routes/wC:$P/routes/wE M9KC_WORK=$W/c10lp-ram106/out/builds:$R/force2:$R/force:$W/c10lp-rw106/out/builds M9KC_OUT=$O/w36c_out_codes.json python3 ramout_codes_w36.py > $L/out_codes.log 2>&1
python3 $W/c10lp-ram106/mapping/m9kown.py $W/m9k-run/codes/table_20dfaa0.jsonl.gz $O/w36c_out_codes.json $O/w36c_out_codes_own.json > $L/out_own.log 2>&1 || { log "own failed"; touch $O/o36c.done; exit 1; }
python3 ramout_check.py $O/w36c_out_codes_own.json $O/w36c_out_check.json > $L/out_check.log 2>&1 || { log "check failed"; touch $O/o36c.done; exit 1; }
python3 ramoutentry_w36c.py $O/w36c_out_entry.json.gz > $L/out_entry.log 2>&1 || { log "entry failed"; touch $O/o36c.done; exit 1; }
log "codes, own, check, entry done"
RAM_COL=X13 python3 -u rampool_out_w36c.py out $O/x13_out_candidates_w36c.json.gz $O/w36c_out_entry.json.gz $P/chain/w6_codes_in.json > $L/out_pool_X13.log 2>&1
log "pool done rc=$?"; touch $O/o36c.done
