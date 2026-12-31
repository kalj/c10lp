#!/bin/bash
# strictplace measurement (Tycho 31 Dec): box 17,13,24,16 only, 50 designs (seeds 290000-290049), same settings as ev2
# (C10LP_STRICTPLACE=1 SV_MAXREG=60 --regions 1), checkout c10lp-ev2r (04ac351, ev2 b1's tables).
# A: the default out/labconn.json (box 4,8,9,14: strictplace exits, nextpnr places alone); B: labconn.json for the box.
W=/home/kalle/claude-c10lp-workdir; C=$W/c10lp-ev2r; D=$W/sp-run; L=$D/logs
cd $C || exit 1
export C10LP_GOALD=1 C10LP_ENTRY74=1 C10LP_PREFER=$W/ev2-run/prefer1.json NEXTPNR_DIR=$W/nextpnr-ev2r
for arm in A2 B2; do
  [ -f $W/HOLD ] && { echo "$(date '+%F %T') HOLD: stop" >> $L/sp.log; break; }
  if [ $arm = A2 ]; then cp -p $D/labconn_default.json out/labconn.json; else cp -p $D/labconn_17_13_24_16.json out/labconn.json; fi
  t0=$(date +%s)
  env SV_GRID=8,4 SV_GRID_Y=13,13 SV_GRID_X=17,24 C10LP_STRICTPLACE=1 SV_MAXREG=60 SV_RES=$D/res_$arm.json timeout 7200 nice -n 5 python3 -u mapping/strictval.py 50 290000 --jobs 12 --regions 1 > $L/$arm.log 2>&1
  echo "$(date '+%F %T') arm $arm done in $(( $(date +%s) - t0 )) s: $(grep 'fresh designs' $L/$arm.log | tail -1)" >> $L/sp.log
done
cp -p $D/labconn_default.json out/labconn.json; echo "$(date '+%F %T') all done (default labconn restored)" >> $L/sp.log
