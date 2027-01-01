#!/bin/bash
# #106 RAM validation batch 1 (Tycho 1 Jan 04:10): c10lp-ram106 at 5104f5e, loaded tables (md5s match), strict db 06c565de8d3492d3,
# nextpnr-rv106 (copy of nextpnr-f1); 600 designs seeds 820000-820599. Watchdog: "certified, DIFFERENT" in the log = false
# certificate -> stop the batch at once (files kept); MemAvailable < 10 GB -> stop.
W=/home/kalle/claude-c10lp-workdir; R=$W/ram106-run; L=$R/logs
cd $W/c10lp-ram106 || exit 1
export NEXTPNR_DIR=$W/nextpnr-rv106 C10LP_GOALD=1 C10LP_RAM106=1 RV_RAM=1 RV_RES=out/ramval_b1.json
unset C10LP_PREFER C10LP_RIM_RULE
echo "$(date '+%F %T') start 600 from 820000 --jobs 14" >> $L/rv1_driver.log
setsid bash -c "exec timeout 21600 python3 -u mapping/romval.py 600 820000 --jobs 14" > $L/rv1.log 2>&1 & P=$!
while kill -0 $P 2>/dev/null; do sleep 20
  if grep -q "certified, DIFFERENT" $L/rv1.log; then echo "$(date '+%F %T') FALSE CERTIFICATE: $(grep 'certified, DIFFERENT' $L/rv1.log | head -1); stopping" >> $L/rv1_driver.log; touch $R/RV1_FALSE; kill -TERM -$P; fi
  m=$(awk '/MemAvailable/{print int($2/1048576)}' /proc/meminfo); [ $m -lt 10 ] && { echo "$(date '+%F %T') MemAvailable $m GB: stopping" >> $L/rv1_driver.log; kill -TERM -$P; }
  [ -f $R/RV1_STOP ] && { echo "$(date '+%F %T') STOP file" >> $L/rv1_driver.log; kill -TERM -$P; rm -f $R/RV1_STOP; }
done
wait $P; echo "$(date '+%F %T') romval rc=$?: $(grep -a 'designs,' $L/rv1.log | tail -1)" >> $L/rv1_driver.log; touch $R/rv1.done
