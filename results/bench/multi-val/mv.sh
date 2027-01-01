#!/bin/bash
# #106/#96 multi-val (Tycho 1 Jan ~11:10): romval with RV_MULTI=1 in c10lp-mv106 (f339b5d), nextpnr-mv106. Waits for setup.done and for bl7's
# whole-die strictval (PGID 209709) to end (ram-wide keeps priority). Sanity RV_RAM RV_NARROW 9 from 860000 (Tycho: 9/9 certified and
# identical); on only with 9/9/9. Then (a) RV_RAM RV_NARROW RV_COMB 300 from 870000, (b) RV_RAM RV_MIX RV_NARROW RV_SHALLOW RV_COMB 300 from
# 871000, (c) ROMs only 300 from 872000; each with a fresh RV_RES, --jobs 14.
# Stop rule: a certified design with every branch honoured and any difference stops it (files kept). "not compared": logged as NOTCOMPARED
# (first one reported to Tycho), no stop. MemAvailable < 10 GB or the STOP file stops it.
W=/home/kalle/claude-c10lp-workdir; R=$W/mv106-run; L=$R/logs
log() { echo "$(date '+%F %T') $*" >> $L/driver.log; }
while [ ! -f $R/setup.done ]; do sleep 30; done
while kill -0 -209709 2>/dev/null; do sleep 30; done
cd $W/c10lp-mv106 || exit 1
export NEXTPNR_DIR=$W/nextpnr-mv106 C10LP_GOALD=1 C10LP_RAM106=1 RV_MULTI=1
unset C10LP_PREFER C10LP_RIM_RULE RV_RAM RV_COMB RV_NARROW RV_SHALLOW RV_MIX RV_PARTIAL
false_rec() { python3 -c "
import json,sys
try: d=json.load(open('$1'))
except Exception: sys.exit()
print(' '.join(k for k,v in d.items() if v.get('certified') and v.get('identical') is False and (v.get('honoured') or [0,1])[0]==(v.get('honoured') or [0,1])[1]))"; }
runval() {  # N SEED0 RES LOG
  log "start $1 from $2 --jobs 14, RV_RES=$3 (RV_RAM=${RV_RAM:-} RV_MIX=${RV_MIX:-} RV_NARROW=${RV_NARROW:-} RV_SHALLOW=${RV_SHALLOW:-} RV_COMB=${RV_COMB:-})"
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
for f in out/multi_sanity.json out/multi_a.json out/multi_b.json out/multi_c.json; do [ -e $f ] && { log "$f exists: not fresh"; touch $R/mv.done; exit 1; }; done
RV_RAM=1 RV_NARROW=1 runval 9 860000 out/multi_sanity.json $L/sanity.log
OK=$(python3 -c "
import json; d=json.load(open('out/multi_sanity.json'))
c=sum(v['certified'] for v in d.values()); i=sum(v.get('identical') is True for v in d.values())
print('ok' if len(d)==9 and c==9 and i==9 else 'BAD', len(d), c, i)")
log "sanity: $OK"
[ "${OK%% *}" = ok ] || { log "sanity not as Tycho's: no main run"; touch $R/mv.done; exit 1; }
[ -f $R/FALSE ] && { touch $R/mv.done; exit 1; }
RV_RAM=1 RV_NARROW=1 RV_COMB=1 runval 300 870000 out/multi_a.json $L/a.log
[ -f $R/FALSE ] && { touch $R/mv.done; exit 1; }
RV_RAM=1 RV_MIX=1 RV_NARROW=1 RV_SHALLOW=1 RV_COMB=1 runval 300 871000 out/multi_b.json $L/b.log
[ -f $R/FALSE ] && { touch $R/mv.done; exit 1; }
runval 300 872000 out/multi_c.json $L/c.log
touch $R/mv.done
