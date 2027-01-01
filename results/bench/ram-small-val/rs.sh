#!/bin/bash
# #106 RAMs of 16 to 256 words (Tycho 1 Jan 08:55): c10lp-rs106 at 81493d5, nextpnr-rs106 (binary d569b76f, build/ and build-strict/),
# tables as the comb run. Sanity: RV_SHALLOW 12 from 833000 (out/ramsmall_sanity.json); on only with 12 certified, 12 identical, 36
# contents controls. Then (a) RV_SHALLOW 300 from 843000 (ramsmall_a), (b) RV_SHALLOW+RV_COMB+RV_NARROW 300 from 844000 (ramsmall_b).
# Stop rule: a certified design with every branch honoured and any difference ("certified, DIFFERENT" in the log, or such a record)
# stops it (files kept). MemAvailable < 10 GB stops it.
W=/home/kalle/claude-c10lp-workdir; R=$W/rs106-run; L=$R/logs
cd $W/c10lp-rs106 || exit 1
export NEXTPNR_DIR=$W/nextpnr-rs106 C10LP_GOALD=1 C10LP_RAM106=1 RV_RAM=1 RV_SHALLOW=1
unset C10LP_PREFER C10LP_RIM_RULE RV_COMB RV_NARROW RV_PARTIAL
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
for f in out/ramsmall_sanity.json out/ramsmall_a.json out/ramsmall_b.json; do [ -e $f ] && { log "$f exists: not fresh"; touch $R/rs.done; exit 1; }; done
runval 12 833000 out/ramsmall_sanity.json $L/sanity.log
OK=$(python3 -c "
import json; d=json.load(open('out/ramsmall_sanity.json'))
c=sum(v['certified'] for v in d.values()); i=sum(v['identical'] is True for v in d.values()); k=sum(sum(v.get('contents_control') or []) for v in d.values())
print('ok' if len(d)==12 and c==12 and i==12 and k==36 else 'BAD', len(d), c, i, k)")
log "sanity: $OK"
[ "${OK%% *}" = ok ] || { log "sanity not as Tycho's: no main run"; touch $R/rs.done; exit 1; }
[ -f $R/FALSE ] && { touch $R/rs.done; exit 1; }
runval 300 843000 out/ramsmall_a.json $L/a.log
[ -f $R/FALSE ] && { touch $R/rs.done; exit 1; }
export RV_COMB=1 RV_NARROW=1; runval 300 844000 out/ramsmall_b.json $L/b.log
touch $R/rs.done
