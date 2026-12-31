#!/bin/bash
# condition 3, full run: all 9,515 class-b one-cell codes + 30 controls, 12 workers, 4 GB virtual memory per process
cd /home/kalle/claude-c10lp-workdir/gate74-run
ulimit -v 4000000; export OPENBLAS_NUM_THREADS=1
echo "$(date '+%F %T') start" >> logs/cfull.state
/usr/bin/time -v python3 complete.py cfull 12 > logs/cfull.log 2>&1; echo "$(date '+%F %T') rc $?" >> logs/cfull.state
