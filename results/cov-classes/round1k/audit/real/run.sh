#!/bin/bash
# The #84 audit (Tycho 2 Jan 18:48; Karl approved per Tycho; Kepler on #84, comment 8312765237): 2,772 drawn PIPs (draw.json bc2e99bb), 4 chunks of 693.
# Settings as the round's run.sh; changed only: paths, names, chunk count, seeds 1160NA / 1160NB.
# Per chunk two runs side by side, as the reuse tests: A = --nets 20 --pack 5, B = --nets 30 --pack 4, --builds 10 --controls 4 (10 planned to keep 8),
# 12 workers, VARY=1, master 1895d23 worktree c10lp-us978, #56's routed file, placeholder pcodes (gap PIPs have no model bits). Seeds 1150NA / 1150NB.
# Judge pjB8.py (a2776f3b: answer needs >= 8 honoured, >= 4 controls, no far bit; CRC bytes dropped) per chunk and run, then xref both ways.
# Stop at 2x the estimate: per process timeout 8400 s (estimate ~75 min per chunk of 693); STOP file stops before the next chunk. HOLD waits.
# The key (key/SEL.json) is never read here. Answers are hashed per chunk (logs/answers_hashed_cN.txt) and all at the end.
W=/home/kalle/claude-c10lp-workdir; D=$W/audit84-run; C=$W/c10lp-us978; cd $C
log() { echo "$(date '+%F %T') $*" >> $D/logs/driver.log; }
export NEXTPNR_DIR=$W/nextpnr-us978 C10LP_GOALD=1 C10LP_FUZZ_ROUTED_FILE=$W/bprobe-run/routed_hops.json C10LP_FUZZ_VARY=1; unset C10LP_ENTRY56 C10LP_PREFER
run() { c=$1; r=$2; nets=$3; pack=$4; s=$5; b=out/a84_${c}${r}_builds; mkdir -p $b; n=$(python3 -c "import json;print(len(json.load(open('$D/chunks/$c.json'))))")
  log "$c$r start (nets $nets pack $pack seed $s, $n PIPs)"
  env C10LP_FUZZ=$C/$b /usr/bin/time -f "%M KB %e s" -o $D/logs/$c$r.time timeout 8400 python3 -u mapping/tiersample.py --farspan 4 --hops $D/chunks/$c.json --pcodes $D/chunks/${c}_pcodes.json --keys $n --builds 10 --controls 4 --pack $pack --nets $nets --workers 12 --seed $s --out out/a84_$c$r.json > $D/logs/$c$r.log 2>&1
  log "$c$r rc=$? $(find $b -name '*.rbf' | wc -l) builds $(tail -1 $D/logs/$c$r.time)"; }
t0=$(date +%s); log "audit start; hops $(sha256sum $D/hops.json | cut -c1-16); pjB8 $(sha256sum $D/pjB8.py | cut -c1-8); worktree $(git rev-parse --short HEAD)"
for i in 1 2 3 4; do c=c$i
  [ -f $D/STOP ] && { log "STOP file: not starting $c"; break; }
  while [ -f $W/HOLD ]; do sleep 60; done
  ts=$(date +%s); run $c A 20 5 1160${i}1 & sleep 60; run $c B 30 4 1160${i}2 & wait; tb=$(date +%s)
  export OPENBLAS_NUM_THREADS=1
  for r in A B; do (ulimit -v 12582912; python3 $D/pjB8.py $D/chunks/$c.json out/a84_$c${r}_builds $D/judged/${c}${r}_c.json $D/judged/${c}${r}_local.json > $D/logs/pj_$c$r.log 2>&1; log "judge $c$r rc=$? $(tail -1 $D/logs/pj_$c$r.log)") & done; wait
  (ulimit -v 12582912; python3 $W/pbh2-run/xref.py $D/judged/${c}A_local.json out/a84_${c}B_builds $D/judged/xref_${c}AinB.json > $D/logs/x${c}AB.log 2>&1) &
  (ulimit -v 12582912; python3 $W/pbh2-run/xref.py $D/judged/${c}B_local.json out/a84_${c}A_builds $D/judged/xref_${c}BinA.json > $D/logs/x${c}BA.log 2>&1) & wait
  sha256sum $D/judged/${c}*.json $D/judged/xref_${c}*.json > $D/logs/answers_hashed_$c.txt
  log "TIMING $c: builds $(( (tb-ts)/60 )) min, judge+xref $(( ($(date +%s)-tb)/60 )) min; judged and hashed"
done
log "audit done: $(( ($(date +%s)-t0)/60 )) min wall"; sha256sum $D/judged/*.json > $D/logs/answers_hashed.txt; touch $D/done
