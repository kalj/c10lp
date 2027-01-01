#!/bin/bash
# #116 corpus check (Tycho 1 Jan 04:05): fresh mulx and romx corpora (m9kcorpus.py) in c10lp-m116 (c9090317), 1000 each
cd /home/kalle/claude-c10lp-workdir/c10lp-m116
NPAR=10 timeout 7200 python3 -u mapping/m9kcorpus.py 1000 116001 mulx > ../m116-run/logs/mulx.log 2>&1 &
sleep 120
NPAR=10 timeout 7200 python3 -u mapping/m9kcorpus.py 1000 116002 romx > ../m116-run/logs/romx.log 2>&1 &
wait; touch ../m116-run/corpus.done
