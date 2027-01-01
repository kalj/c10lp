#!/bin/bash
# bl6 = BACKLOG item 3 (#69 Part B ownership tie, 120 builds), 1 Jan 2027: fresh worktree c10lp-bl6 at master 74d1552 (copy.txt
# inputs, cp -p). Solved keys: r3-226's classsolve_accepted_sib (the local file is gone; the pushed results/r3-226 .json.gz unpacked).
# As r3-249: owntie's sample (Random(69) over the sorted main corpus, 120 builds) copied (no links) into out/fuzz_corpus; sdecode
# build, then the C10LP_OWN build; owntie under ulimit -v 32 GB + timeout 4800 s (2x the expected 40 min). Push to results/bl6/.
set -u
W=/home/kalle/claude-c10lp-workdir; C=$W/c10lp-bl6; D=$W/bl6-run; L=$D/logs; COMMIT=74d15528
IDX=$W/c10lp/out/corpus_index.pkl; SOLVED=$D/classsolve_accepted_sib226.json
log() { echo "$(date '+%F %T') $*" >> $L/driver.log; }
memav() { awk '/MemAvailable/{print int($2/1048576)}' /proc/meminfo; }
[ -e $C ] || git -C $W/c10lp worktree add -q --detach $C $COMMIT || { log "worktree add failed"; exit 1; }
cd $C; n=0; while read f; do [ -e $f ] && continue; [ -e $W/c10lp/$f ] || continue; mkdir -p $(dirname $f); cp -p $W/c10lp/$f $f && n=$((n+1)); done < $W/fill-run/copy.txt
[ "$(git rev-parse HEAD | cut -c1-8)" = "$COMMIT" ] || { log "worktree not at $COMMIT"; exit 1; }
[ -s $SOLVED ] || zcat $W/c10lp-queue/results/r3-226/classsolve_accepted_sib226.json.gz > $SOLVED
[ -s $SOLVED ] && [ -s $IDX ] || { log "missing inputs"; exit 1; }
export C10LP_INDEX=$IDX C10LP_GOALD=1; unset C10LP_PREFER C10LP_RIM_RULE C10LP_RAM106
t0=$(date +%s); log "start at $COMMIT ($n inputs), MemAvailable $(memav) GB, solved $(md5sum < $SOLVED | cut -c1-8)"
mkdir -p out/fuzz_corpus
python3 - >> $L/driver.log 2>&1 <<'E'
import glob, os, random, shutil
src = "/home/kalle/claude-c10lp-workdir/c10lp/out/fuzz_corpus"
r = sorted(glob.glob(os.path.join(src, "*.rbf")))
s = random.Random(69).sample(r, min(120, len(r)))
n = 0
for f in s:
    shutil.copy2(f, "out/fuzz_corpus/")
    rj = f.replace(".rbf", ".route.json")
    if os.path.exists(rj):
        shutil.copy2(rj, "out/fuzz_corpus/"); n += 1
print(f"sample: {len(s)} of {len(r)} corpus builds copied, {n} with route.json")
E
log "sample copied: $(find out/fuzz_corpus -maxdepth 1 -name '*.rbf' | wc -l) .rbf"
JOBS=8 python3 flow/sdecode.py build 2>> $L/sdecode.err | tail -1 > $D/own_bl6.txt
log "sdecode build: $(cat $D/own_bl6.txt)"
C10LP_OWN=1 C10LP_OWN_SOLVED=$SOLVED JOBS=8 python3 flow/sdecode.py build 2>> $L/sdecode.err | tail -2 >> $D/own_bl6.txt
log "sdecode own build: $(tail -1 $D/own_bl6.txt)"
pk=0; mmin=99; t1=$(date +%s)
setsid bash -c "ulimit -v 32000000; exec env C10LP_OWN=1 timeout 4800 python3 -u mapping/owntie.py --builds 120" > $L/owntie.log 2>&1 &
P=$!; log "owntie pid/PGID $P"
while kill -0 $P 2>/dev/null; do
  sleep 15
  r=$(awk '/VmRSS/{print $2}' /proc/$P/status 2>/dev/null); r=${r:-0}; [ $r -gt $pk ] && pk=$r
  m=$(memav); [ $m -lt $mmin ] && mmin=$m
  if [ $m -lt 12 ]; then log "MemAvailable $m GB < 12, stopping it"; kill -TERM -$P; sleep 5; kill -KILL -$P 2>/dev/null; fi
done
wait $P; rc=$?
cat $L/owntie.log >> $D/own_bl6.txt
gz=no; [ -s out/owntie.json ] && { gzip -9c out/owntie.json > $D/owntie_bl6.json.gz; gz=yes; }
dt=$(( ($(date +%s) - t0) / 60 )); dt1=$(( ($(date +%s) - t1) / 60 ))
log "rc=$rc owntie $dt1 min (total $dt min) peak $((pk/1048576)) GB MemAvailable min $mmin GB, json.gz $gz"
{ echo "# bl6: BACKLOG item 3, #69 Part B ownership tie on 120 builds (benny, 1 Jan 2027)"; echo
  echo "Fresh worktree \`c10lp-bl6\` at master \`$COMMIT\` (copy.txt inputs). Main index via \`C10LP_INDEX\` (read-only). owntie.py's sample"
  echo "(\`Random(69)\` over the sorted main corpus, 120 builds) copied with route.json into \`out/fuzz_corpus\` (no links), so owntie takes"
  echo "all 120 (same set). Solved keys for \`C10LP_OWN_SOLVED\`: results/r3-226/classsolve_accepted_sib226.json.gz unpacked (bl3 skipped this"
  echo "item because the local r3-226 file was gone). \`C10LP_GOALD=1\`; sdecode build, then the \`C10LP_OWN=1\` build; owntie under"
  echo "\`ulimit -v 32000000\` + \`timeout 4800\`. r3-249 (60 builds, 9dbb664) for comparison: results/r3-249."; echo
  echo "**Done**: owntie rc=$rc, $dt1 min (total $dt min), peak RSS $(awk "BEGIN{printf \"%.1f\", $pk/1048576}") GB, MemAvailable min $mmin GB."; echo
  echo '```'; cat $D/own_bl6.txt; echo '```'; } > $D/report.md
R=$W/c10lp-results; ( cd $R && flock $W/r3-252-run/logs/push.lock sh -c "git pull -q --rebase && mkdir -p results/bl6 && cp -p $D/report.md $D/own_bl6.txt $D/run.sh results/bl6/ && { [ -s $D/owntie_bl6.json.gz ] && cp -p $D/owntie_bl6.json.gz results/bl6/ || true; } && git add results/bl6 && git commit -q -m 'bl6: BACKLOG 3 owntie 120 builds (rc=$rc, $dt min)

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_01EsqNNyfVZs1Y2vLbEkpobG' && git push -q origin HEAD:results" ) >> $L/push.log 2>&1 && log "pushed $(git -C $R log -1 --format=%h)" || log "push failed"
log "driver finished"; touch $D/bl6.done
