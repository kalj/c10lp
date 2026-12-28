#!/bin/bash
# #56 entry: far-span probes per (key, class), packed (--pack 5), C10LP_ENTRY56=1, each chunk with the #60 control; 2x-time stop
cd /home/kalle/dev/fpga/vidor4000/c10lp-p56; J=/home/kalle/.claude/jobs/0dca02a8/tmp
for b in edge_01 edge_02 holenext_01 holenext_02; do
  f=$J/p56/p56_$b.json; n=$(python3 -c "import json; print(len(json.load(open('$f'))))"); to=$(( 2 * (180 + 8 * n) ))
  echo "$(date +%H:%M:%S) start $b ($n probes, timeout ${to}s)"
  C10LP_GOALD=1 C10LP_ENTRY56=1 C10LP_FUZZ=$J/p56/builds $J/peak.sh timeout $to python3 mapping/tiersample.py --farspan 4 --hops $f --keys $n --builds 6 --workers 8 --pack 5 --seed 5600$(echo $b | tr -dc 0-9) --out $J/p56/tp_$b.json > $J/p56/tp_$b.log 2>&1
  echo "$(date +%H:%M:%S) end $b: $(tail -1 $J/p56/tp_$b.log)"
  grep -v "^\s" $J/p56/tp_$b.log | grep "sampled of\|far cells" | tail -2
  python3 -c "
import json; r=json.load(open('$J/p56/tp_$b.json')); c=r.get('R4_X5_Y14_N0_I28->C4_X6_Y10_N0_I20'); print('  control:', c and (c['verdict'], c.get('far verdict','')[:60]))" 2>/dev/null
done
