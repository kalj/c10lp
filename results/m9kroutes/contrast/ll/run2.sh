#!/bin/bash
# m9k-contrast pilot driver (benny, 2026-12-31): waits for the m9k-holdout builds (m9kh-run/builds.done), then runs the
# 330 forced builds of plan_ll_run.json with W=22, stops on HOLD.  Touches ll.done.
W=/home/kalle/claude-c10lp-workdir; R=$W/m9kc-run; L=$R/logs/driver.log
log() { echo "$(date '+%F %T') $*" >> $L; }
log "LL full run (after the pilot gate)"
while [ ! -f $W/m9kh-run/builds.done ]; do sleep 30; done
[ -f $W/HOLD ] && { log "HOLD present: not starting"; exit 1; }
log "LL start: $(python3 -c "import json;print(len(json.load(open('$R/plan_ll_run.json'))['builds']))") forced builds, W=22"
cd $R && W=22 nice -n 5 timeout 900 python3 -u pilot.py run $R/plan_ll_run.json $W/c10lp-m9kc/out/m9kc_ll > $R/logs/ll.log 2>&1
log "LL rc=$?: $(tail -2 $R/logs/ll.log | tr '\n' ' ')"
touch $R/ll.done; log "driver finished"
