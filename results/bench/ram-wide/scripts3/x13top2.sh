#!/bin/bash
# X13_Y9 bit 17 (Tycho 1 Jan task 1): rampw5 = X13 Y13/Y17 (third sites of bit 17's classes), seeds 20200-20299 (jobs 2-199; 0-1 built as the
# 13:47 test), routes wG/wH; then the chain with wE-wH -> chain/o36d (pool X13 only). Stops at rw106-run/STOP.
W=/home/kalle/claude-c10lp-workdir; R=$W/ram106-run; P=$W/rw106-run; O=$P/chain/o36d; L=$O/logs
log() { echo "$(date '+%F %T') $*" >> $L/o36d.log; }
log "builds start"
cd $W/c10lp-rw106 && NPAR=16 timeout 3600 python3 -u $P/rampw5.py run 2 198 > $P/logs/pw5_run.log 2>&1
log "builds: $(tail -1 $P/logs/pw5_run.log); wG $(ls $P/routes/wG | wc -l), wH $(ls $P/routes/wH | wc -l)"
[ -e $P/STOP ] && { log "STOP"; touch $O/o36d.done; exit 1; }
cd $R && M9KC_ROUTES=$R/routes/A:$R/routes/gA:$R/routes/fA:$P/routes/wA:$P/routes/wC:$P/routes/wE:$P/routes/wG M9KC_WORK=$W/c10lp-ram106/out/builds:$R/force2:$R/force:$W/c10lp-rw106/out/builds M9KC_OUT=$O/w36d_out_codes.json python3 ramout_codes_w36.py > $L/out_codes.log 2>&1
python3 $W/c10lp-ram106/mapping/m9kown.py $W/m9k-run/codes/table_20dfaa0.jsonl.gz $O/w36d_out_codes.json $O/w36d_out_codes_own.json > $L/out_own.log 2>&1 || { log "own failed"; touch $O/o36d.done; exit 1; }
python3 ramout_check.py $O/w36d_out_codes_own.json $O/w36d_out_check.json > $L/out_check.log 2>&1 || { log "check failed"; touch $O/o36d.done; exit 1; }
python3 ramoutentry_w36d.py $O/w36d_out_entry.json.gz > $L/out_entry.log 2>&1 || { log "entry failed"; touch $O/o36d.done; exit 1; }
log "codes, own, check, entry done"
RAM_COL=X13 python3 -u rampool_out_w36d.py out $O/x13_out_candidates_w36d.json.gz $O/w36d_out_entry.json.gz $P/chain/w6_codes_in.json > $L/out_pool_X13.log 2>&1
log "pool done rc=$?"; touch $O/o36d.done
