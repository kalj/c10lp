#!/bin/bash
# step C with 3-cell write-enable codes, rerun of sweep/dual (dual: I11 undriven for all 3 cells) + pool for column $1; codes from $2
W=/home/kalle/claude-c10lp-workdir; R=$W/ram106-run; T=$2; cd $R
python3 raminhold3.py $R/${T}_inhold.json $R/${T}_codes_in.json > $R/logs/${T}_inhold.log 2>&1 || exit 1
RAM_COL=$1 python3 -u rampool3.py in $R/${T}_entry_candidates.json.gz $R/${T}_inhold.json $R/${T}_codes_in.json > $R/logs/${T}_pool.log 2>&1
touch $R/${T}.done
