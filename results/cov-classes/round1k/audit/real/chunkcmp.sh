#!/bin/bash
# per chunk, after the driver's "TIMING cN ... judged and hashed" line (answers hashed first): nocause.py for A and B, then compare84.py v3 over
# all chunks judged so far (the final AUDIT_local.json: one run over all four after c4), then extra84.py. Log logs/cmp.log (own file).
W=/home/kalle/claude-c10lp-workdir; D=$W/audit84-run; cd $W/c10lp-us978 || exit 1
log() { echo "$(date '+%F %T') $*" >> $D/logs/cmp.log; }
export NEXTPNR_DIR=$W/nextpnr-us978 C10LP_GOALD=1 OPENBLAS_NUM_THREADS=1
for i in 1 2 3 4; do c=c$i
  while ! grep -qE "^[0-9-]+ [0-9:]+ TIMING $c: .*judged and hashed$" $D/logs/driver.log; do sleep 30; done
  for r in A B; do (ulimit -v 12582912; python3 $D/nocause.py $c $r > $D/logs/nc_$c$r.log 2>&1); log "nocause $c$r rc=$? $(tail -1 $D/logs/nc_$c$r.log | cut -c1-200)"; done
  python3 $D/compare84.py > $D/logs/cmp_$c.log 2>&1; log "compare84 after $c rc=$? | $(tr '\n' ' ' < $D/logs/cmp_$c.log | cut -c1-600)"
  cp -p $D/compare84.json $D/judged/compare84_after_$c.json 2>/dev/null
  python3 $D/extra84.py > $D/logs/extra_$c.log 2>&1; log "extra84 after $c rc=$? | $(head -1 $D/logs/extra_$c.log)"
done
log "all chunks compared"; touch $D/cmp.done
