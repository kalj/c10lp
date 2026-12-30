#!/bin/bash
# m9k-holdout (#106, coordinator "c10lp tycho" 30 Dec ~22:35): held-out builds for the sweep + dual of the 2-cell M9K output
# codes. mapping/m9kroutes2.py at research/106 186edc4 (worktree c10lp-m9kh), fresh seeds: rom2 7036..7053 (18 draws x 392 =
# 7,056 builds) and rom2p --placed 7108..7111 (4 x 392 = 1,568). Starts when cert3 is done; bl4 keeps priority: while bl4
# runs, 6 workers per draw, after it 28. Between draws: STOP / fill-run/STOP, wait on HOLD or MemAvailable < 15 GB.
# Stop rule: failed builds > 2% of those made so far, or the build phase past 3 h (2x the expected ~1 h + bl4's tail).
W=/home/kalle/claude-c10lp-workdir; R=$W/m9kh-run; L=$R/logs/driver.log; C=$W/c10lp-m9kh
log() { echo "$(date '+%F %T') $*" >> $L; }
cd $C || exit 1
[ "$(git rev-parse --short HEAD)" = 186edc4 ] || { log "STOP: worktree not at 186edc4"; exit 1; }
until [ -f $W/cert3/done ]; do sleep 60; done
log "cert3 done: start"; T0=$(date +%s); ok=0; bad=0
draw() { local k=$1 s=$2 p=$3 out=$4 work=$5
  [ -f $R/STOP ] || [ -f $W/fill-run/STOP ] && { log "STOP before $k"; return 1; }
  while [ -f $W/HOLD ] || [ $(awk '/MemAvailable/{print int($2/1048576)}' /proc/meminfo) -lt 15 ]; do
    log "waiting (HOLD or MemAvailable < 15 GB) before $k"; sleep 120; done
  local w=28; [ -f $W/bl4-run/all.done ] || w=6
  local t=$(date +%s); log "$k seed $s start (W=$w)"
  M9KR_OUT=$out M9KR_WORK=$work W=$w timeout 7200 python3 mapping/m9kroutes2.py 1 $s $p > $R/logs/$k.log 2>&1
  local line=$(head -1 $R/logs/$k.log)
  local o=$(echo "$line" | grep -o "'ok': [0-9]*" | grep -o '[0-9]*$'); o=${o:-0}
  local n=$(echo "$line" | awk '{print $NF}'); n=${n:-0}; [ "$n" -eq "$n" ] 2>/dev/null || n=0
  ok=$((ok + o)); bad=$((bad + n - o))
  log "$k done ($(( ($(date +%s) - t) / 60 )) min): $line | total ok $ok, failed $bad"
  [ $((ok + bad)) -gt 0 ] && [ $((bad * 100)) -gt $(( (ok + bad) * 2 )) ] && { log "STOP: failed builds > 2% ($bad of $((ok + bad)))"; touch $R/FAILSTOP; return 1; }
  [ $(( $(date +%s) - T0 )) -gt 10800 ] && { log "STOP: build phase past 3 h"; touch $R/TIMESTOP; return 1; }
  return 0; }
for k in $(seq 36 53); do draw rom2_$k $((7000 + k)) "" $C/out/m9kroutes2h $C/out/tmp/rcf_m9k2h || break; done
if [ ! -f $R/FAILSTOP ] && [ ! -f $R/TIMESTOP ] && [ ! -f $R/STOP ]; then
  for k in 8 9 10 11; do draw rom2p_$k $((7100 + k)) --placed $C/out/m9kroutes2ph $C/out/tmp/rcf_m9kph || break; done; fi
log "builds finished: ok $ok, failed $bad"; touch $R/builds.done
