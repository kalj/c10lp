#!/bin/bash
# step C over all RAM builds: ramp 200-499 (routes/A, B) + forced (routes/gA, gB: ramforce2; fA, fB: the first WE trial at X25_Y10)
W=/home/kalle/claude-c10lp-workdir; R=$W/ram106-run
cd $W/c10lp-ram106 && M9KC_ROUTES=$R/routes/A:$R/routes/gA:$R/routes/fA M9KC_WORK=$W/c10lp-ram106/out/builds:$R/force2:$R/force M9KC_OUT=$R/all_codes_in.json M9KC_MIN=3 python3 mapping/m9kcodes_in.py > $R/logs/c_codes.log 2>&1 || exit 1
cd $R && python3 raminhold2.py $R/all_inhold.json $R/all_codes_in.json > $R/logs/c_inhold.log 2>&1 || exit 1
python3 -u rampool2.py in $R/all_entry_candidates.json.gz $R/all_inhold.json $R/all_codes_in.json > $R/logs/c_pool.log 2>&1
touch $R/stepc.done
