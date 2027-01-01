#!/bin/bash
# #106 RAM inputs from LUTs, adders and pins (Tycho 1 Jan 07:40): c10lp-rc106 at e9893b6, nextpnr-rc106 (c54af70 + route-caps + placer-region, uarch e9893b6),
# tables as the narrow run. Sanity: 24 from 831000 (out/ramcomb_sanity.json); on only with >= 22 certified, all certified identical, 3 contents
# controls each, and every refusal a constant pin or at X13_Y11. Then RV_COMB 300 from 841000 (ramcomb_b1) and RV_COMB+RV_NARROW 300 from 842000 (ramcomb_narrow_b1).
# Stop rule: a certified design with every branch honoured and any difference ("certified, DIFFERENT" in the log, or such a record)
# stops it (files kept). MemAvailable < 10 GB stops it.
W=/home/kalle/claude-c10lp-workdir; R=$W/rc106-run; L=$R/logs
cd $W/c10lp-rc106 || exit 1
export NEXTPNR_DIR=$W/nextpnr-rc106 C10LP_GOALD=1 C10LP_RAM106=1 RV_RAM=1 RV_COMB=1
unset C10LP_PREFER C10LP_RIM_RULE
log() { echo "$(date '+%F %T') $*" >> $L/driver.log; }
false_rec() { python3 -c "
import json,sys
try: d=json.load(open('$1'))
except Exception: sys.exit()
print(' '.join(k for k,v in d.items() if v.get('certified') and v.get('identical') is False and (v.get('honoured') or [0,1])[0]==(v.get('honoured') or [0,1])[1]))"; }
runval() {  # N SEED0 RES LOG
  log "start $1 from $2 --jobs 14, RV_RES=$3"
  RV_RES=$3 setsid bash -c "exec timeout 21600 python3 -u mapping/romval.py $1 $2 --jobs 14" > $4 2>&1 & P=$!
  while kill -0 $P 2>/dev/null; do sleep 20
    F=$(false_rec $3)
    if grep -q "certified, DIFFERENT" $4 || [ -n "$F" ]; then log "STOP RULE: $(grep 'certified, DIFFERENT' $4 | head -1) $F"; touch $R/FALSE; kill -TERM -$P; fi
    m=$(awk '/MemAvailable/{print int($2/1048576)}' /proc/meminfo); [ $m -lt 10 ] && { log "MemAvailable $m GB: stopping"; kill -TERM -$P; }
    [ -f $R/STOP ] && { log "STOP file"; kill -TERM -$P; rm -f $R/STOP; }
  done
  wait $P; rc=$?; log "romval rc=$rc: $(grep -a 'designs,' $4 | tail -1)"; return $rc; }
runval 24 831000 out/ramcomb_sanity.json $L/sanity.log
OK=$(python3 -c "
import json; d=json.load(open('out/ramcomb_sanity.json'))
c=sum(v['certified'] for v in d.values()); i=sum(v['identical'] is True for v in d.values()); k=sum(sum(v.get('contents_control') or []) for v in d.values())
bad=[k_ for k_,v in d.items() if not v['certified'] and not (v['site']=='X13_Y11' or 'constant' in v.get('why','').lower())]
print('ok' if len(d)==24 and c>=22 and i==c and k==3*i and not bad else 'BAD', len(d), c, i, k, ' '.join(bad))")
log "sanity: $OK"
[ "${OK%% *}" = ok ] || { log "sanity not as Tycho's: no main run"; touch $R/rc.done; exit 1; }
[ -f $R/FALSE ] && { touch $R/rc.done; exit 1; }
runval 300 841000 out/ramcomb_b1.json $L/b1.log
[ -f $R/FALSE ] && { touch $R/rc.done; exit 1; }
export RV_NARROW=1; runval 300 842000 out/ramcomb_narrow_b1.json $L/b2.log
touch $R/rc.done
