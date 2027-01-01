#!/bin/bash
# RAM outputs over all 56 positions (Tycho 1 Jan): after the 3,000 ramp builds, the ROM OUT chain: codes -> ownership -> checks 1+2 -> out entry -> pooled (y mod 4), X13 and X25 in parallel
W=/home/kalle/claude-c10lp-workdir; R=$W/ram106-run; cd $R
while [ ! -f $R/aq_x25.done ]; do [ -f $R/STOP ] && exit 1; sleep 30; done
M9KC_ROUTES=$R/routes/A:$R/routes/gA:$R/routes/fA M9KC_WORK=$W/c10lp-ram106/out/builds:$R/force2:$R/force M9KC_OUT=$R/outq_codes.json python3 ramout_codes.py > logs/outq_codes.log 2>&1 || exit 1
python3 $W/c10lp-ram106/mapping/m9kown.py $W/m9k-run/codes/table_20dfaa0.jsonl.gz $R/outq_codes.json $R/outq_codes_own.json > logs/outq_own.log 2>&1 || exit 1
python3 ramout_check.py $R/outq_codes_own.json $R/outq_check.json > logs/outq_check.log 2>&1 || exit 1
sed 's#R_ + "/out_codes_own.json"#R_ + "/outq_codes_own.json"#' ramoutentry.py > ramoutentryq.py
python3 ramoutentryq.py $R/outq_entry.json.gz > logs/outq_entry.log 2>&1 || exit 1
sed 's#W + "/ram106-run/out_codes_own.json"#W + "/ram106-run/outq_codes_own.json"#' rampool_out4.py > rampool_outq.py
for c in X13 X25; do RAM_COL=$c python3 -u rampool_outq.py out $R/${c,,}_outq_candidates.json.gz $R/outq_entry.json.gz $R/c3x13_codes_in.json > logs/outq_pool_$c.log 2>&1 & done; wait
touch $R/outallq.done
