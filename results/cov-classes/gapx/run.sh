#!/bin/bash
# Column-distance reuse test (Tycho 2 Jan ~15:35): 500 PIPs (hops.json), --builds 10 --controls 4, A = --nets 20 --pack 5 (seed 115301),
# B = --nets 30 --pack 4 (seed 115302), 12 workers, VARY=1, master 1895d23 worktree, #56's routed file, placeholder codes. One run at a time:
# A starts when MemAvailable >= 14 GB, B after A when >= 22 GB (room for the round's v3 and the records run). Each run is stopped at twice its
# expected time (A ~50 min -> 6000 s, B ~60 min -> 7200 s). Then pjB8 per run, xref both ways, answers hashed. The key is never read here.
W=/home/kalle/claude-c10lp-workdir; D=$W/gapx-run; C=$W/c10lp-us978; cd $C
log() { echo "$(date '+%F %T') $*" >> $D/logs/driver.log; }
export NEXTPNR_DIR=$W/nextpnr-us978 C10LP_GOALD=1 C10LP_FUZZ_ROUTED_FILE=$W/bprobe-run/routed_hops.json C10LP_FUZZ_VARY=1; unset C10LP_ENTRY56 C10LP_PREFER
gate() { while [ $(awk '/MemAvailable/ {print int($2/1048576)}' /proc/meminfo) -lt $1 ]; do sleep 30; done; }
run() { r=$1; nets=$2; pack=$3; s=$4; lim=$5; mkdir -p out/gapx_${r}_builds; log "run $r start (nets $nets pack $pack seed $s, timeout $lim s, MemAvailable $(awk '/MemAvailable/ {print int($2/1048576)}' /proc/meminfo) GB)"
  env C10LP_FUZZ=$C/out/gapx_${r}_builds /usr/bin/time -f "%M KB %e s" -o $D/logs/$r.time timeout $lim python3 -u mapping/tiersample.py --farspan 4 --hops $D/hops.json --pcodes $D/pcodes.json --keys 500 --builds 10 --controls 4 --pack $pack --nets $nets --workers 12 --seed $s --out out/gapx_$r.json > $D/logs/$r.log 2>&1
  log "run $r rc=$? $(find out/gapx_${r}_builds -name '*.rbf' | wc -l) builds $(tail -1 $D/logs/$r.time)"; }
gate 14; run A 20 5 115301 6000; gate 22; run B 30 4 115302 7200
export OPENBLAS_NUM_THREADS=1
for r in A B; do (ulimit -v 12582912; python3 $D/pjB8.py $D/hops.json out/gapx_${r}_builds $D/${r}_c.json $D/${r}_local.json > $D/logs/pj_$r.log 2>&1; log "judge $r rc=$? $(tail -1 $D/logs/pj_$r.log)") & done; wait
(ulimit -v 12582912; python3 $W/pbh2-run/xref.py $D/A_local.json out/gapx_B_builds $D/xref_AinB.json > $D/logs/xAB.log 2>&1) & (ulimit -v 12582912; python3 $W/pbh2-run/xref.py $D/B_local.json out/gapx_A_builds $D/xref_BinA.json > $D/logs/xBA.log 2>&1) & wait
sha256sum $D/A_c.json $D/B_c.json $D/A_local.json $D/B_local.json $D/xref_AinB.json $D/xref_BinA.json > $D/logs/answers_hashed.txt; log "judged and hashed (before the key is read)"; touch $D/done
