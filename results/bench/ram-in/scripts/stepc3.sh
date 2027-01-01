#!/bin/bash
# step C with 3-cell write-enable codes (Tycho 1 Jan): codes over all A builds, sweep/dual over all B, pooled test for column $1 only
W=/home/kalle/claude-c10lp-workdir; R=$W/ram106-run; T=$2
cd $W/c10lp-ram106 && M9KC_ROUTES=$R/routes/A:$R/routes/gA:$R/routes/fA M9KC_WORK=$W/c10lp-ram106/out/builds:$R/force2:$R/force M9KC_OUT=$R/${T}_codes_in.json M9KC_MIN=3 python3 mapping/m9kcodes_in.py > $R/logs/${T}_codes.log 2>&1 || exit 1
cd $R && python3 raminhold3.py $R/${T}_inhold.json $R/${T}_codes_in.json > $R/logs/${T}_inhold.log 2>&1 || exit 1
RAM_COL=$1 python3 -u rampool3.py in $R/${T}_entry_candidates.json.gz $R/${T}_inhold.json $R/${T}_codes_in.json > $R/logs/${T}_pool.log 2>&1
touch $R/${T}.done
