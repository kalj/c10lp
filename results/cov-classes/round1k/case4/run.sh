#!/bin/bash
# Probe of the round's 4 surviving v3 cases at their own positions (Tycho 2 Jan ~15:48): 1 predicted bit off + 3 unexplained bits that other
# routed PIPs don't explain. Prediction = the frozen tile prediction (key/PRED.json 3012e7d5, hashed before any build; never read here).
# Waits until gapx's run A builds have ended (its tiersample, pid 296929), then A (--nets 20 --pack 5, seed 115401) and B (--nets 30 --pack 4,
# seed 115402) one after the other, --builds 10 --controls 4, --farspan 4 (far reading on), 12 workers; pjB8 per run, xref both ways, answers hashed.
W=/home/kalle/claude-c10lp-workdir; D=$W/case4-run; C=$W/c10lp-us978; cd $C
log() { echo "$(date '+%F %T') $*" >> $D/logs/driver.log; }
export NEXTPNR_DIR=$W/nextpnr-us978 C10LP_GOALD=1 C10LP_FUZZ_ROUTED_FILE=$W/bprobe-run/routed_hops.json C10LP_FUZZ_VARY=1; unset C10LP_ENTRY56 C10LP_PREFER
log "waiting for gapx run A (pid 296929)"; while kill -0 296929 2>/dev/null; do sleep 20; done; log "gapx run A ended"
run() { r=$1; nets=$2; pack=$3; s=$4; mkdir -p out/case4_${r}_builds; log "run $r start (nets $nets pack $pack seed $s)"
  env C10LP_FUZZ=$C/out/case4_${r}_builds /usr/bin/time -f "%M KB %e s" -o $D/logs/$r.time timeout 3600 python3 -u mapping/tiersample.py --farspan 4 --hops $D/hops.json --pcodes $D/pcodes.json --keys 4 --builds 10 --controls 4 --pack $pack --nets $nets --workers 12 --seed $s --out out/case4_$r.json > $D/logs/$r.log 2>&1
  log "run $r rc=$? $(find out/case4_${r}_builds -name '*.rbf' | wc -l) builds $(tail -1 $D/logs/$r.time)"; }
run A 20 5 115401; run B 30 4 115402
export OPENBLAS_NUM_THREADS=1
for r in A B; do (ulimit -v 12582912; python3 $D/pjB8.py $D/hops.json out/case4_${r}_builds $D/${r}_c.json $D/${r}_local.json > $D/logs/pj_$r.log 2>&1; log "judge $r rc=$? $(tail -1 $D/logs/pj_$r.log)") & done; wait
(ulimit -v 12582912; python3 $W/pbh2-run/xref.py $D/A_local.json out/case4_B_builds $D/xref_AinB.json > $D/logs/xAB.log 2>&1) & (ulimit -v 12582912; python3 $W/pbh2-run/xref.py $D/B_local.json out/case4_A_builds $D/xref_BinA.json > $D/logs/xBA.log 2>&1) & wait
sha256sum $D/A_c.json $D/B_c.json $D/A_local.json $D/B_local.json $D/xref_AinB.json $D/xref_BinA.json > $D/logs/answers_hashed.txt; log "judged and hashed"; touch $D/done
