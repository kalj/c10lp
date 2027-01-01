#!/bin/bash
# ram-wide part 2, X25 inputs again on the pushed X25 file's own route set (stepc3.sh: routes A gA fA, holdout B gB fB) + wA / wB, because the
# first chain ran X25 on c5's X13 set (s* + tA), which has fewer X25 builds (13 of the X25 file's "in" came out thin there, all for fewer uses).
W=/home/kalle/claude-c10lp-workdir; R=$W/ram106-run; O=$W/rw106-run/chain; L=$O/logs
cd $W/c10lp-ram106 && M9KC_ROUTES=$R/routes/A:$R/routes/gA:$R/routes/fA:$W/rw106-run/routes/wA M9KC_WORK=$W/c10lp-ram106/out/builds:$R/force2:$R/force:$W/c10lp-rw106/out/builds M9KC_OUT=$O/w6x25_codes_in.json M9KC_MIN=3 python3 mapping/m9kcodes_in.py > $L/x25_codes.log 2>&1 || exit 1
cd $R && python3 raminhold3_w6.py $O/w6x25_inhold.json $O/w6x25_codes_in.json > $L/x25_inhold.log 2>&1 || exit 1
RAM_COL=X25 python3 -u rampool3_w6.py in $O/x25_entry_candidates_w6b.json.gz $O/w6x25_inhold.json $O/w6x25_codes_in.json > $L/x25_pool.log 2>&1
touch $O/x25.done
