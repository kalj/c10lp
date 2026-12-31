#!/bin/bash
# P2 (Tycho 31 Dec): the 214 row-Y20 switches held by #51, measured at their own positions; method checks passed (10/10
# positive confirmed, 9/9 measured negatives caught, 1 not measured); master f17d157, worktree c10lp-p2; measurement only
W=/home/kalle/claude-c10lp-workdir; P=$W/p2-run; L=$P/logs; cd $W/c10lp-p2 || exit 1
[ -f $W/HOLD ] && { echo "$(date '+%F %T') p214: HOLD, not started" >> $L/driver.log; exit 1; }
echo "$(date '+%F %T') p214: start at $(git rev-parse --short HEAD)" >> $L/driver.log
env C10LP_GOALD=1 C10LP_FUZZ_VARY=1 C10LP_FUZZ_AVOID=out/avoid_r139.json C10LP_FUZZ=$W/c10lp-p2/out/p2_214_builds OPENBLAS_NUM_THREADS=1 \
  timeout 14400 /usr/bin/time -v -o $L/p214.time python3 -u mapping/tiersample.py --farspan 4 --hops $P/hops214.json \
  --codes out/classsolve_accepted_worker.json --keys 214 --builds 8 --controls 8 --pack 5 \
  --workers 8 --seed 3112602 --out out/p2_214.json > $L/p214.log 2>&1
echo "$(date '+%F %T') p214: rc=$? $(find $W/c10lp-p2/out/p2_214_builds -name '*.rbf' | wc -l) builds; $(grep -E 'Maximum resident|Elapsed' $L/p214.time | tr -s ' ' | tr '\n' ' ')" >> $L/driver.log
touch $P/p214.done
