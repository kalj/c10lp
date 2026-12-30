#!/bin/bash
# m9k-contrast pilot driver (benny, 2026-12-31): waits for the m9k-holdout builds (m9kh-run/builds.done), then runs the
# 330 forced builds of plan_pilot.json with W=22, stops on HOLD.  Touches pilot.done.
W=/home/kalle/claude-c10lp-workdir; R=$W/m9kc-run; L=$R/logs/driver.log
log() { echo "$(date '+%F %T') $*" >> $L; }
log "waiting for m9kh-run/builds.done"
while [ ! -f $W/m9kh-run/builds.done ]; do sleep 30; done
[ -f $W/HOLD ] && { log "HOLD present: not starting"; exit 1; }
log "pilot start: $(python3 -c "import json;print(len(json.load(open('$R/plan_pilot.json'))['builds']))") forced builds, W=22"
cd $R && W=22 nice -n 5 timeout 10800 python3 -u pilot.py run $R/plan_pilot.json $W/c10lp-m9kc/out/m9kc_pilot > $R/logs/pilot.log 2>&1
log "pilot rc=$?: $(tail -2 $R/logs/pilot.log | tr '\n' ' ')"
touch $R/pilot.done; log "driver finished"
