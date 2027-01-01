#!/bin/bash
# ram-wide output top-up (Tycho 1 Jan ~12:20): rampw3 builds 20..1799 (the yield check did 0..19: 20/20 with all 36 read pins at the asked site),
# then the output chain of o36/run.sh with routes wC (measure) / wD (held out) added: codes over A gA fA wA wC, pools X13 + X25, key unchanged.
W=/home/kalle/claude-c10lp-workdir; R=$W/ram106-run; P=$W/rw106-run; O=$P/chain/o36b; L=$O/logs
log() { echo "$(date '+%F %T') $*" >> $L/o36b.log; }
log "builds start"
cd $W/c10lp-rw106 && NPAR=12 timeout 7200 python3 -u $P/rampw3.py run 20 1780 > $P/logs/pw3_run.log 2>&1
log "builds: $(tail -1 $P/logs/pw3_run.log); wC $(ls $P/routes/wC | wc -l), wD $(ls $P/routes/wD | wc -l)"
[ -e $P/STOP ] && { log "STOP"; exit 1; }
cd $R && M9KC_ROUTES=$R/routes/A:$R/routes/gA:$R/routes/fA:$P/routes/wA:$P/routes/wC M9KC_WORK=$W/c10lp-ram106/out/builds:$R/force2:$R/force:$W/c10lp-rw106/out/builds M9KC_OUT=$O/w36b_out_codes.json python3 ramout_codes_w36.py > $L/out_codes.log 2>&1 || { log "codes failed"; exit 1; }
python3 $W/c10lp-ram106/mapping/m9kown.py $W/m9k-run/codes/table_20dfaa0.jsonl.gz $O/w36b_out_codes.json $O/w36b_out_codes_own.json > $L/out_own.log 2>&1 || { log "own failed"; exit 1; }
python3 ramout_check.py $O/w36b_out_codes_own.json $O/w36b_out_check.json > $L/out_check.log 2>&1 || { log "check failed"; exit 1; }
python3 ramoutentry_w36b.py $O/w36b_out_entry.json.gz > $L/out_entry.log 2>&1 || { log "entry failed"; exit 1; }
log "codes, own, check, entry done"
for c in X13 X25; do RAM_COL=$c python3 -u rampool_out_w36b.py out $O/${c,,}_out_candidates_w36b.json.gz $O/w36b_out_entry.json.gz $P/chain/w6_codes_in.json > $L/out_pool_$c.log 2>&1 & done; wait
log "pools done"; touch $O/o36b.done
