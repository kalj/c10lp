#!/bin/bash
# #106 unread-val (Tycho 1 Jan ~12:20): romval with RV_UNREAD=1 in c10lp-uv106 (f059757), nextpnr-uv106. Waits for setup.done and for
# multi-val's driver to end (mv106-run/mv.done). The wide output top-up keeps priority (it runs alongside, 12 Quartus builds).
# Always C10LP_GOALD=1 C10LP_RAM106=1 RV_RAM=1 RV_UNREAD=1. Sanity: 9 from 880000 in setting (b) (Tycho: 36 from 880000 all certified and
# identical); on only with 9/9/9. Then (a) RV_NARROW RV_COMB 200 from 882000, (b) RV_NARROW RV_SHALLOW RV_COMB 200 from 883000, (c) RV_MULTI
# RV_NARROW RV_SHALLOW RV_COMB 200 from 884000; each with a fresh RV_RES named out/unread_*.json (not a design's name), --jobs 14.
# Stop rule as multi-val: a certified design with every branch honoured and any difference stops it (files kept). "not compared": logged as
# NOTCOMPARED, every one reported to Tycho (here it means Quartus removed something we keep), no stop. MemAvailable < 10 GB or STOP stops it.
W=/home/kalle/claude-c10lp-workdir; R=$W/uv106-run; L=$R/logs
log() { echo "$(date '+%F %T') $*" >> $L/driver.log; }
while [ ! -f $R/setup.done ]; do sleep 30; done
while [ ! -f $W/mv106-run/mv.done ]; do sleep 30; done
cd $W/c10lp-uv106 || exit 1
export NEXTPNR_DIR=$W/nextpnr-uv106 C10LP_GOALD=1 C10LP_RAM106=1 RV_RAM=1 RV_UNREAD=1
unset C10LP_PREFER C10LP_RIM_RULE RV_MULTI RV_COMB RV_NARROW RV_SHALLOW RV_MIX RV_PARTIAL
false_rec() { python3 -c "
import json,sys
try: d=json.load(open('$1'))
except Exception: sys.exit()
print(' '.join(k for k,v in d.items() if v.get('certified') and v.get('identical') is False and (v.get('honoured') or [0,1])[0]==(v.get('honoured') or [0,1])[1]))"; }
runval() {  # N SEED0 RES LOG
  log "start $1 from $2 --jobs 14, RV_RES=$3 (RV_UNREAD=$RV_UNREAD RV_MULTI=${RV_MULTI:-} RV_RAM=${RV_RAM:-} RV_MIX=${RV_MIX:-} RV_NARROW=${RV_NARROW:-} RV_SHALLOW=${RV_SHALLOW:-} RV_COMB=${RV_COMB:-})"
  RV_RES=$3 setsid bash -c "exec timeout 21600 python3 -u mapping/romval.py $1 $2 --jobs 14" > $4 2>&1 & P=$!
  nc=0
  while kill -0 $P 2>/dev/null; do sleep 20
    F=$(false_rec $3)
    if grep -q "certified, DIFFERENT" $4 || [ -n "$F" ]; then log "STOP RULE: $(grep 'certified, DIFFERENT' $4 | head -1) $F"; touch $R/FALSE; kill -TERM -$P; fi
    n=$(grep -c "certified, not compared" $4); [ $n -gt $nc ] && { log "NOTCOMPARED: $(grep 'certified, not compared' $4 | sed -n "$((nc+1)),${n}p" | tr '\n' ';')"; nc=$n; }
    m=$(awk '/MemAvailable/{print int($2/1048576)}' /proc/meminfo); [ $m -lt 10 ] && { log "MemAvailable $m GB: stopping"; kill -TERM -$P; }
    [ -f $R/STOP ] && { log "STOP file"; kill -TERM -$P; rm -f $R/STOP; }
  done
  wait $P; rc=$?; log "romval rc=$rc: $(grep -a 'designs,' $4 | tail -1)"; return $rc; }
for f in out/unread_sanity.json out/unread_a.json out/unread_b.json out/unread_c.json; do [ -e $f ] && { log "$f exists: not fresh"; touch $R/uv.done; exit 1; }; done
RV_NARROW=1 RV_SHALLOW=1 RV_COMB=1 runval 9 880000 out/unread_sanity.json $L/sanity.log
OK=$(python3 -c "
import json; d=json.load(open('out/unread_sanity.json'))
c=sum(v['certified'] for v in d.values()); i=sum(v.get('identical') is True for v in d.values())
print('ok' if len(d)==9 and c==9 and i==9 else 'BAD', len(d), c, i)")
log "sanity: $OK"
[ "${OK%% *}" = ok ] || { log "sanity not as Tycho's: no main run"; touch $R/uv.done; exit 1; }
[ -f $R/FALSE ] && { touch $R/uv.done; exit 1; }
RV_NARROW=1 RV_COMB=1 runval 200 882000 out/unread_a.json $L/a.log
[ -f $R/FALSE ] && { touch $R/uv.done; exit 1; }
RV_NARROW=1 RV_SHALLOW=1 RV_COMB=1 runval 200 883000 out/unread_b.json $L/b.log
[ -f $R/FALSE ] && { touch $R/uv.done; exit 1; }
RV_MULTI=1 RV_NARROW=1 RV_SHALLOW=1 RV_COMB=1 runval 200 884000 out/unread_c.json $L/c.log
touch $R/uv.done
