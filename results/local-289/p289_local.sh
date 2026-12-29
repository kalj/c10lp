#!/bin/bash
# #102 r3-289, zen's share: far-span probes of r3-281's unevidenced switches at their own positions (default tables)
cd /home/kalle/dev/fpga/vidor4000/c10lp; J=/home/kalle/.claude/jobs/0dca02a8/tmp
for f in $(ls $J/p289/p289_local_*.json | sort); do
  b=$(basename $f .json); n=$(python3 -c "import json; print(len(json.load(open('$f'))))"); to=$(( 2 * (180 + 8 * n) ))
  echo "$(date +%H:%M:%S) start $b ($n probes, timeout ${to}s)"
  C10LP_GOALD=1 C10LP_FUZZ=$J/p289/builds $J/peak.sh timeout $to python3 mapping/tiersample.py --farspan 4 --hops $f --keys $n --builds 6 --workers 8 --pack 5 --seed 1070$(echo $b | tr -dc 0-9 | tail -c 2) --out $J/p289/tp_$b.json > $J/p289/tp_$b.log 2>&1
  echo "$(date +%H:%M:%S) end $b: $(tail -1 $J/p289/tp_$b.log)"
done
