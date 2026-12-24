#!/bin/bash
W=/home/kalle/claude-c10lp-workdir; R=$W/r3-275-run; cd $W/c10lp-r3-275
echo "$(date) start: lewire.py at $(git rev-parse --short HEAD), index $W/c10lp/out/corpus_index.pkl -> $R/scratch" >> $R/logs/driver.log
C10LP_INDEX=$W/c10lp/out/corpus_index.pkl nice -n 10 /usr/bin/time -v python3 $R/run275.py $PWD $R/scratch > $R/logs/lewire.log 2>&1
rc=$?
echo "$(date) lewire rc=$rc $(grep -E 'Elapsed|Maximum resident' $R/logs/lewire.log | tr -s ' ' | tr '\n' ';')" >> $R/logs/driver.log
echo "$(date) driver finished" >> $R/logs/driver.log
