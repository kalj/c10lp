#!/bin/bash
# RAM outputs over all 56 positions (Tycho 1 Jan): after the 3,000 ramp builds, the ROM OUT chain: codes -> ownership -> checks 1+2 -> out entry -> pooled (y mod 4), X13 and X25 in parallel
W=/home/kalle/claude-c10lp-workdir; R=$W/ram106-run; cd $R
while [ ! -f $R/a2_x25.done ]; do [ -f $R/STOP ] && exit 1; sleep 30; done
M9KC_ROUTES=$R/routes/A:$R/routes/gA:$R/routes/fA M9KC_WORK=$W/c10lp-ram106/out/builds:$R/force2:$R/force M9KC_OUT=$R/out56_codes.json python3 ramout_codes.py > logs/out56_codes.log 2>&1 || exit 1
python3 $W/c10lp-ram106/mapping/m9kown.py $W/m9k-run/codes/table_20dfaa0.jsonl.gz $R/out56_codes.json $R/out56_codes_own.json > logs/out56_own.log 2>&1 || exit 1
python3 ramout_check.py $R/out56_codes_own.json $R/out56_check.json > logs/out56_check.log 2>&1 || exit 1
sed 's#R_ + "/out_codes_own.json"#R_ + "/out56_codes_own.json"#' ramoutentry.py > ramoutentry56.py
python3 ramoutentry56.py $R/out56_entry.json.gz > logs/out56_entry.log 2>&1 || exit 1
sed 's#W + "/ram106-run/out_codes_own.json"#W + "/ram106-run/out56_codes_own.json"#' rampool_out4.py > rampool_out56.py
for c in X13 X25; do RAM_COL=$c python3 -u rampool_out56.py out $R/${c,,}_out56_candidates.json.gz $R/out56_entry.json.gz $R/c3x13_codes_in.json > logs/out56_pool_$c.log 2>&1 & done; wait
touch $R/outall.done
