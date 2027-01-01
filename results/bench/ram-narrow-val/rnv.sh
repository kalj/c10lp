#!/bin/bash
# #106 narrow RAM validation (Tycho 1 Jan 06:20): c10lp-rnv106 at 9bb6d08, loaded tables (md5 as batch 1), strict db 06c565de8d3492d3,
# nextpnr-rnv106. Sanity: 12 designs from 830000 (out/ramnarrow_sanity.json); the run goes on only with 12 certified, 12 identical and
# 36 of 36 contents controls. Then 300 from 840000 (out/ramnarrow_b1.json). Stop rule: a certified design with every branch honoured
# and any difference ("certified, DIFFERENT" in the log, or such a record) stops it (files kept). MemAvailable < 10 GB stops it.
W=/home/kalle/claude-c10lp-workdir; R=$W/rnv106-run; L=$R/logs
cd $W/c10lp-rnv106 || exit 1
export NEXTPNR_DIR=$W/nextpnr-rnv106 C10LP_GOALD=1 C10LP_RAM106=1 RV_RAM=1 RV_NARROW=1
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
runval 12 830000 out/ramnarrow_sanity.json $L/sanity.log
OK=$(python3 -c "
import json; d=json.load(open('out/ramnarrow_sanity.json'))
c=sum(v['certified'] for v in d.values()); i=sum(v['identical'] is True for v in d.values()); k=sum(sum(v.get('contents_control') or []) for v in d.values())
print(f'{len(d)} {c} {i} {k}')")
log "sanity: designs certified identical contents-controls = $OK"
[ "$OK" = "12 12 12 36" ] || { log "sanity not as Tycho's: no main run"; touch $R/rnv.done; exit 1; }
[ -f $R/FALSE ] && { touch $R/rnv.done; exit 1; }
runval 300 840000 out/ramnarrow_b1.json $L/b1.log
touch $R/rnv.done
