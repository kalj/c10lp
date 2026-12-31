#!/bin/bash
# P2 (Tycho 31 Dec): rerun of the inconclusive keys of the 214 (--builds 12, as planned), measured at their own positions; method checks passed (10/10
# positive confirmed, 9/9 measured negatives caught, 1 not measured); master f17d157, worktree c10lp-p2; measurement only
W=/home/kalle/claude-c10lp-workdir; P=$W/p2-run; L=$P/logs; cd $W/c10lp-p2 || exit 1
[ -f $W/HOLD ] && { echo "$(date '+%F %T') prerun: HOLD, not started" >> $L/driver.log; exit 1; }
echo "$(date '+%F %T') prerun: start at $(git rev-parse --short HEAD)" >> $L/driver.log
env C10LP_GOALD=1 C10LP_FUZZ_VARY=1 C10LP_FUZZ_AVOID=out/avoid_r139.json C10LP_FUZZ=$W/c10lp-p2/out/p2_rerun_builds OPENBLAS_NUM_THREADS=1 \
  timeout 14400 /usr/bin/time -v -o $L/prerun.time python3 -u mapping/tiersample.py --farspan 4 --hops $P/hops_rerun.json \
  --codes out/classsolve_accepted_worker.json --keys $(python3 -c "import json;print(len(json.load(open('$P/hops_rerun.json'))))") --builds 12 --controls 8 --pack 5 \
  --workers 8 --seed 3112603 --out out/p2_rerun.json > $L/prerun.log 2>&1
echo "$(date '+%F %T') prerun: rc=$? $(find $W/c10lp-p2/out/p2_rerun_builds -name '*.rbf' | wc -l) builds; $(grep -E 'Maximum resident|Elapsed' $L/prerun.time | tr -s ' ' | tr '\n' ' ')" >> $L/driver.log
touch $P/prerun.done
