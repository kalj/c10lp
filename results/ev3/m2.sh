#!/bin/bash
# ev3 extra stream (Tycho: LE_BUFFER->C4 row 1 unused in the pilot -> r1 stops, its time goes to C4->LI row 20).
# The driver's pilot gate counted released LE_BUFFER->C4 row-1 switches too (5) and started r1; r1 (PGID 3043590) was
# stopped by hand at 07:2x and this runs the 200 r21 designs in its place. Same env and stop rule as run.sh.
W=/home/kalle/claude-c10lp-workdir; C=$W/c10lp-ev3; D=$W/ev3-run; L=$D/logs
cd $C || exit 1
export C10LP_GOALD=1 C10LP_ENTRY74=1 NEXTPNR_DIR=$W/nextpnr-ev3 C10LP_PREFER=$D/prefer.json
unset C10LP_RIM_RULE C10LP_ENTRY56 C10LP_ENTRY106 C10LP_FUZZ_ALLSLOTS
setsid bash -c "exec env SV_GRID=8,4 SV_GRID_Y=21,21 SV_GRID_X=9,24 SV_SPREAD=1 C10LP_STRICTPLACE=1 SV_MAXREG=60 SV_RES=$D/res_m2_r21.json timeout 14400 python3 -u mapping/strictval.py 200 300700 --jobs 7 --regions 3" > $L/m2_r21.log 2>&1 &
P=$!; echo "$(date '+%F %T') m2 r21: 200 designs from 300700, PGID $P" >> $L/driver.log
while kill -0 $P 2>/dev/null; do
  sleep 30
  B=$(python3 - $D/res_m2_r21.json <<'PY'
import json, sys, os
f = sys.argv[1]; out = []
if os.path.exists(f):
    try: d = json.load(open(f))
    except Exception: d = {}
    for k, e in d.items():
        if not e.get("certified"): continue
        hon = (e.get("xcheck") or {}).get("honoured")
        if e.get("equivalent") is False or (e.get("identical") is False and not e.get("unverified") and bool(hon) and hon[0] == hon[1]): out.append(k)
print(" ".join(out))
PY
)
  if [ -n "$B" ] || grep -q 'equivalent False' $L/m2_r21.log; then echo "$(date '+%F %T') m2: CERTIFIED BUT NOT IDENTICAL / NOT EQUIVALENT: stopping ($B)" >> $L/driver.log; touch $D/FALSE; kill -TERM -$P; break; fi
  [ -f $W/HOLD ] && { echo "$(date '+%F %T') m2: HOLD: stopping" >> $L/driver.log; kill -TERM -$P; break; }
  [ -f $D/STOP ] && { echo "$(date '+%F %T') m2: STOP file: stopping" >> $L/driver.log; kill -TERM -$P; break; }
done
echo "$(date '+%F %T') m2 r21 done: $(grep 'fresh designs' $L/m2_r21.log | tail -1)" >> $L/driver.log; touch $D/m2.done
