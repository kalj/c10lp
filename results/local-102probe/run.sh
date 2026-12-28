#!/bin/bash
# #102 (Kepler): position-level far-span probes of the 4,795 held entered switches, zen's half (5 chunks, each with the
# #60 control); starts after #56's local probes (driver 2879978) and the tripwire; default goal-D settings; 2x-time stop
while kill -0 2879978 2>/dev/null; do sleep 60; done
while pgrep -f trip78.sh >/dev/null; do sleep 60; done
cd /home/kalle/dev/fpga/vidor4000/c10lp; J=/home/kalle/.claude/jobs/0dca02a8/tmp
for f in $(ls $J/ph/ph_local_*.json | sort); do
  b=$(basename $f .json); n=$(python3 -c "import json; print(len(json.load(open('$f'))))"); to=$(( 2 * (180 + 8 * n) ))
  echo "$(date +%H:%M:%S) start $b ($n probes, timeout ${to}s)"
  C10LP_GOALD=1 C10LP_FUZZ=$J/ph/builds $J/peak.sh timeout $to python3 mapping/tiersample.py --farspan 4 --hops $f --keys $n --builds 6 --workers 8 --pack 5 --seed 1020$(echo $b | tr -dc 0-9) --out $J/ph/tp_$b.json > $J/ph/tp_$b.log 2>&1
  echo "$(date +%H:%M:%S) end $b: $(tail -1 $J/ph/tp_$b.log)"
  grep -v "^\s" $J/ph/tp_$b.log | grep "sampled of\|far cells" | tail -2
  python3 -c "
import json; r=json.load(open('$J/ph/tp_$b.json')); c=r.get('R4_X5_Y14_N0_I28->C4_X6_Y10_N0_I20'); print('  control:', c and (c['verdict'], c.get('far verdict','')[:60]))" 2>/dev/null
done
