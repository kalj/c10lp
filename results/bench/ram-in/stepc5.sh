#!/bin/bash
# X13 top-up (Tycho 1 Jan), stepc5: stepc4 on the pushed X13 file's route set (routes/s*, the files older than 00:43:30) + the top-up: step C as stepc3.sh (3-cell WE codes) over the old builds + the X13_Y11 top-up (routes/tA, tB from
# c10lp-rn106, seeds >= 5000; even measure, odd holdout), pooled test for column X13.   stepc4.sh TAG
W=/home/kalle/claude-c10lp-workdir; R=$W/ram106-run; T=$1
[ -d $R/routes/tA ] || exit 1
cd $W/c10lp-ram106 && M9KC_ROUTES=$R/routes/sA:$R/routes/sgA:$R/routes/sfA:$R/routes/tA M9KC_WORK=$W/c10lp-ram106/out/builds:$R/force2:$R/force:$W/c10lp-rn106/out/builds M9KC_OUT=$R/${T}_codes_in.json M9KC_MIN=3 python3 mapping/m9kcodes_in.py > $R/logs/${T}_codes.log 2>&1 || exit 1
cd $R && python3 raminhold5.py $R/${T}_inhold.json $R/${T}_codes_in.json > $R/logs/${T}_inhold.log 2>&1 || exit 1
RAM_COL=X13 python3 -u rampool5.py in $R/${T}_entry_candidates.json.gz $R/${T}_inhold.json $R/${T}_codes_in.json > $R/logs/${T}_pool.log 2>&1
touch $R/${T}.done
