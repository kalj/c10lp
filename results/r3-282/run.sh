#!/bin/bash
# r3-282 (coordinator 11:20): #56's entry files from r3-280 on benny's full index. Fresh worktree ../c10lp-r3-282 at 4b9b3b7
# (= 0449813 + docs/goal_d/FLAWS.md). sdecode must give 581,242 / json c48e7ac7f9fe31da (the chipdb is code-identical to
# r3-281's 0449813 check, which must show 266bbf9d64d555f1). Then entry71.py out/entry56_candidates.json <r3-280 outputs as
# corpuscheck_r3280_chunkNN.json.gz> --name entry56. Memory guard: entry71 (full index) is stopped if MemAvailable < 6 GB
# (r3-281's chunks run beside it; their own gate needs 20 GB free to start). Push to results/r3-282/.
W=/home/kalle/claude-c10lp-workdir; D=$W/r3-282-run; L=$D/logs; C=$W/c10lp-r3-282; RS=$W/c10lp-results
log() { echo "$(date '+%F %T') $*" >> $L/driver.log; }
memav() { awk '/MemAvailable/{print int($2/1048576)}' /proc/meminfo; }
cd $W/c10lp && git worktree add -q --detach $C 4b9b3b7 || { log "STOP: worktree"; log "driver finished"; exit 1; }
cd $C; while read f; do [ -e $W/c10lp/$f ] && { mkdir -p $(dirname $f); cp -p $W/c10lp/$f $f; }; done < $W/fill-run/copy.txt
cp -p $W/r3-280-run/../c10lp-r3-281/out/entry56_candidates.json out/ 2>/dev/null || git -C $RS show origin/results:results/local-56/entry56_candidates.json.gz | gunzip > out/entry56_candidates.json
log "worktree at $(git log --oneline -1 | cut -c1-80)"
C10LP_GOALD=1 JOBS=8 python3 flow/sdecode.py build > $L/sdecode.log 2>&1; log "sdecode rc=$? $(tail -1 $L/sdecode.log | cut -c1-50)"
n=$(python3 -c "import json;print(len(json.load(open('out/strict_switches_goald.json'))))"); h=$(sha256sum out/strict_switches_goald.json | cut -c1-16)
{ echo "# r3-282: #56 entry files from r3-280 (results/r3-280/cc280_chunk01-12.json.gz, copied as corpuscheck_r3280_chunkNN.json.gz) on benny's full index ($(stat -c %s $W/c10lp/out/corpus_index.pkl) bytes, 161,911 builds), master $(git rev-parse --short HEAD)"
  echo "# strict_switches_goald $n switches, sha256 $h (expected 581242 / c48e7ac7f9fe31da; strict chipdb at 0449813 = 266bbf9d64d555f1, r3-281's check)"
  echo "# input sha256: entry56_candidates.json $(sha256sum out/entry56_candidates.json | cut -c1-16)"; for f in $D/cc280/*.json.gz; do echo "#   $(basename $f) $(sha256sum $f | cut -c1-16)"; done; } > $D/summary282.txt
if [ "$n" != 581242 ] || [ "$h" != c48e7ac7f9fe31da ]; then log "STOP: strict table $n / $h"; log "driver finished"; exit 1; fi
setsid env C10LP_GOALD=1 C10LP_INDEX=$W/c10lp/out/corpus_index.pkl bash -c "ulimit -v 40000000; exec /usr/bin/time -v -o $L/entry71.time python3 -u mapping/entry71.py out/entry56_candidates.json $D/cc280 --name entry56" > $L/entry71.log 2>&1 &
P=$!; t0=$(date +%s); lo=999; why=""; log "entry71 start pid/PGID $P, MemAvailable $(memav) GB"
while kill -0 $P 2>/dev/null; do m=$(memav); [ $m -lt $lo ] && lo=$m
  if [ -z "$why" ] && [ $m -lt 6 ]; then why="guard: MemAvailable $m GB < 6"; log "$why, stopping PGID $P"; kill -TERM -$P; fi; sleep 2; done
wait $P; rc=$?; log "entry71 rc=$rc $(( ($(date +%s)-t0)/60 )) min, MemAvailable lowest $lo GB $why"
{ echo "## entry71 rc=$rc, $(( ($(date +%s)-t0)/60 )) min, peak RSS $(awk -F': ' '/Maximum resident/{print $2}' $L/entry71.time) kB"; grep -v '^DBG' $L/entry71.log | tail -40; echo "## outputs"; for f in out/entry56_codes.json out/entry56_keys.json; do [ -f $f ] && echo "#   $f sha256 $(sha256sum $f | cut -c1-16)"; done; } >> $D/summary282.txt
if [ "$rc" = 0 ]; then gzip -9c out/entry56_codes.json > $D/entry56_codes.json.gz; gzip -9c out/entry56_keys.json > $D/entry56_keys.json.gz; fi
( exec 9>$W/r3-252-run/logs/push.lock; flock 9; cd $RS && git pull -q --rebase && mkdir -p results/r3-282 && cp -p $D/summary282.txt $D/run.sh results/r3-282/ && { [ "$rc" != 0 ] || cp -p $D/entry56_codes.json.gz $D/entry56_keys.json.gz results/r3-282/; } && grep -v '^DBG' $L/entry71.log > results/r3-282/entry71.log
  git add results/r3-282 && git commit -q -m "r3-282: #56 entry files from r3-280 on the full index (entry71 rc=$rc)

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_01EsqNNyfVZs1Y2vLbEkpobG" && git push -q ) >> $L/push.log 2>&1 && log "pushed: r3-282 rc=$rc" || log "push failed"
log "driver finished"
