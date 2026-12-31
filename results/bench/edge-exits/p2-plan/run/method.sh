#!/bin/bash
# P2 method checks (Tycho 31 Dec): 10 positive (untagged accepted keys used in identical designs today, away from the hole)
# + 10 negative (10 of the 214 with one code cell moved one row, --pcodes); master f17d157, worktree c10lp-p2
W=/home/kalle/claude-c10lp-workdir; P=$W/p2-run; L=$P/logs; cd $W/c10lp-p2 || exit 1
echo "$(date '+%F %T') method: start at $(git rev-parse --short HEAD)" >> $L/driver.log
env C10LP_GOALD=1 C10LP_FUZZ_VARY=1 C10LP_FUZZ_AVOID=out/avoid_r139.json C10LP_FUZZ=$W/c10lp-p2/out/p2method_builds OPENBLAS_NUM_THREADS=1 \
  timeout 7200 /usr/bin/time -v -o $L/method.time python3 -u mapping/tiersample.py --farspan 4 --hops $P/method_hops.json \
  --codes out/classsolve_accepted_worker.json --pcodes $P/method_pcodes.json --keys 21 --builds 8 --controls 8 --pack 5 \
  --workers 6 --seed 3112601 --out out/p2method.json > $L/method.log 2>&1
echo "$(date '+%F %T') method: rc=$? $(find $W/c10lp-p2/out/p2method_builds -name '*.rbf' | wc -l) builds; $(grep -E 'Maximum resident|Elapsed' $L/method.time | tr -s ' ' | tr '\n' ' ')" >> $L/driver.log
touch $P/method.done
