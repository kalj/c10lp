#!/bin/bash
# x13top.sh's chain from the entry step (13:37 the w36c copies still named o36c/w36b_* files; fixed to w36c_*)
W=/home/kalle/claude-c10lp-workdir; R=$W/ram106-run; P=$W/rw106-run; O=$P/chain/o36c; L=$O/logs
log() { echo "$(date '+%F %T') $*" >> $L/o36c.log; }
cd $R && python3 ramoutentry_w36c.py $O/w36c_out_entry.json.gz > $L/out_entry.log 2>&1 || { log "entry failed"; touch $O/o36c.done; exit 1; }
log "entry done"
RAM_COL=X13 python3 -u rampool_out_w36c.py out $O/x13_out_candidates_w36c.json.gz $O/w36c_out_entry.json.gz $P/chain/w6_codes_in.json > $L/out_pool_X13.log 2>&1
log "pool done rc=$?"; touch $O/o36c.done
