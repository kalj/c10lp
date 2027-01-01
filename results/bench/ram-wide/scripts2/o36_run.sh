#!/bin/bash
# ram-wide part 2 outputs again with all 36 read-data buffer inputs (I0..I35); the first chain's ramout_codes kept I18..I26 only.
# Same steps and inputs as chain.sh outputs(); the pools read the inputs' w6_codes_in.json as before.
W=/home/kalle/claude-c10lp-workdir; R=$W/ram106-run; P=$W/rw106-run; O=$P/chain/o36; L=$O/logs
log() { echo "$(date '+%F %T') $*" >> $L/o36.log; }
cd $R && M9KC_ROUTES=$R/routes/A:$R/routes/gA:$R/routes/fA:$P/routes/wA M9KC_WORK=$W/c10lp-ram106/out/builds:$R/force2:$R/force:$W/c10lp-rw106/out/builds M9KC_OUT=$O/w36_out_codes.json python3 ramout_codes_w36.py > $L/out_codes.log 2>&1 || { log "codes failed"; exit 1; }
python3 $W/c10lp-ram106/mapping/m9kown.py $W/m9k-run/codes/table_20dfaa0.jsonl.gz $O/w36_out_codes.json $O/w36_out_codes_own.json > $L/out_own.log 2>&1 || { log "own failed"; exit 1; }
python3 ramout_check.py $O/w36_out_codes_own.json $O/w36_out_check.json > $L/out_check.log 2>&1 || { log "check failed"; exit 1; }
python3 ramoutentry_w36.py $O/w36_out_entry.json.gz > $L/out_entry.log 2>&1 || { log "entry failed"; exit 1; }
log "codes, own, check, entry done"
for c in X13 X25; do RAM_COL=$c python3 -u rampool_out_w36.py out $O/${c,,}_out_candidates_w36.json.gz $O/w36_out_entry.json.gz $P/chain/w6_codes_in.json > $L/out_pool_$c.log 2>&1 & done; wait
log "pools done"; touch $O/o36.done
