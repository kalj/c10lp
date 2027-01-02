#!/bin/bash
# The 386 extra measured positions (Tycho 2 Jan ~16:30): one per class the filter (c6b59158) refuses only by its measured-position rule; selection
# sel386.py 83a1511e -> hops.json e631bd7a, key/SEL.json e955fdda, key/PRED.json a8a3c2bf (tile prediction, local). Starts when gapx's run B has ended.
W=/home/kalle/claude-c10lp-workdir; D=$W/pos386-run; C=$W/c10lp-us978; cd $C
log() { echo "$(date '+%F %T') $*" >> $D/logs/driver.log; }
export NEXTPNR_DIR=$W/nextpnr-us978 C10LP_GOALD=1 C10LP_FUZZ_ROUTED_FILE=$W/bprobe-run/routed_hops.json C10LP_FUZZ_VARY=1; unset C10LP_ENTRY56 C10LP_PREFER
log "waiting for gapx run B to end (a line starting with a date and \"run B rc=\" in gapx-run/logs/driver.log)"; while ! grep -qE "^[0-9-]+ [0-9:]+ run B rc=" $W/gapx-run/logs/driver.log; do sleep 30; done; log "gapx run B ended"
run() { r=$1; nets=$2; pack=$3; s=$4; mkdir -p out/pos386_${r}_builds; log "run $r start (nets $nets pack $pack seed $s)"
  env C10LP_FUZZ=$C/out/pos386_${r}_builds /usr/bin/time -f "%M KB %e s" -o $D/logs/$r.time timeout 7200 python3 -u mapping/tiersample.py --farspan 4 --hops $D/hops.json --pcodes $D/pcodes.json --keys 386 --builds 10 --controls 4 --pack $pack --nets $nets --workers 12 --seed $s --out out/pos386_$r.json > $D/logs/$r.log 2>&1
  log "run $r rc=$? $(find out/pos386_${r}_builds -name '*.rbf' | wc -l) builds $(tail -1 $D/logs/$r.time)"; }
run A 20 5 115501; run B 30 4 115502
export OPENBLAS_NUM_THREADS=1
for r in A B; do (ulimit -v 12582912; python3 $D/pjB8.py $D/hops.json out/pos386_${r}_builds $D/${r}_c.json $D/${r}_local.json > $D/logs/pj_$r.log 2>&1; log "judge $r rc=$? $(tail -1 $D/logs/pj_$r.log)") & done; wait
(ulimit -v 12582912; python3 $W/pbh2-run/xref.py $D/A_local.json out/pos386_B_builds $D/xref_AinB.json > $D/logs/xAB.log 2>&1) & (ulimit -v 12582912; python3 $W/pbh2-run/xref.py $D/B_local.json out/pos386_A_builds $D/xref_BinA.json > $D/logs/xBA.log 2>&1) & wait
sha256sum $D/A_c.json $D/B_c.json $D/A_local.json $D/B_local.json $D/xref_AinB.json $D/xref_BinA.json > $D/logs/answers_hashed.txt; log "judged and hashed"; touch $D/done
