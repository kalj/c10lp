#!/bin/bash
# r3-292 (Kepler's rim sample, #102), zen's share: chunks 021-028, two at a time; default tables at master
cd /home/kalle/dev/fpga/vidor4000/c10lp; J=/home/kalle/.claude/jobs/0dca02a8/tmp
run() { f=$J/r292/r292_$1.json; n=$(python3 -c "import json; print(len(json.load(open('$f'))))"); to=$(( 2 * (180 + 8 * n) ))
  echo "$(date +%H:%M:%S) start $1"
  C10LP_GOALD=1 C10LP_FUZZ=$J/p292/builds_$1 $J/peak.sh timeout $to python3 mapping/tiersample.py --farspan 4 --hops $f --keys $n --builds 6 --workers 8 --pack 5 --seed 1092$1 --out $J/p292/tp_r292_$1.json > $J/p292/tp_r292_$1.log 2>&1
  echo "$(date +%H:%M:%S) end $1: $(tail -1 $J/p292/tp_r292_$1.log)"; }
for pair in "021 022" "023 024" "025 026" "027 028"; do set -- $pair; run $1 & sleep 60; run $2 & wait; done
