#!/bin/bash
# r3-263 group 1b (coordinator message 2026-12-23 ~17:25): after run.sh (groups edge, hole, m9k) logs "driver finished":
# 100 wd designs, seeds 183300+, boxes entirely inside mapping/indegree.pclass's edge band (x <= 1 or x >= 38 or y <= 1 or
# y >= 25), same wrapper (sv263_v2.py = sv263.py + group edge1b; the other three lists unchanged, checked), timeout 2x group
# 1's time (3482 s), same memory guards as run.sh; then the per-group table over all four groups (cov263_v2.py, with the
# entered switches' class counts), report + push "r3-263: Done (with group 1b)".
set -u
W=/home/kalle/claude-c10lp-workdir; C=$W/c10lp-r3-263; Q=$W/c10lp-results
D=$W/r3-263-run; L=$D/logs; RD=$Q/results/r3-263; R=$RD/report.md; TO=3482
RES1=out/strictval_goald_benny_r263_edge.json; RES2=out/strictval_goald_benny_r263_hole.json; RES3=out/strictval_goald_benny_r263_m9k.json
RES4=out/strictval_goald_benny_r263_edge1b.json
log() { echo "$(date) $*" >> "$L/driver.log"; }
push() {
  ( cd "$Q" || exit
    git add results/r3-263 && git -c user.name="c10lp worker" -c user.email="$(git -C $W/c10lp-queue config user.email)" commit -qm "$1

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_01EsqNNyfVZs1Y2vLbEkpobG"
    for i in 1 2 3; do git pull -q --rebase origin results && git push -q origin HEAD:results && exit 0; sleep 10; done
    exit 1 ) || log "PUSH FAILED: $1"
}
mem() { awk '/MemAvailable/ {print int($2/1048576)}' /proc/meminfo; }
summ() { ( cd "$C" && SV_RES="$1" C10LP_GOALD=1 python3 mapping/strictval.py --summary 2>&1 | tail -1 | cut -c1-400 ); }
orphans() { ps -eo pid,ppid,pgid,args | awk -v p="V=$C/out/rd" '$2==1 && $4=="make" && $5=="design" && index($0,p) {print $3}' | sort -u; }
stopall() { kill -TERM -$1 2>/dev/null; sleep 5; for g in $(orphans); do kill -TERM -$g 2>/dev/null; done; sleep 10
  kill -KILL -$1 2>/dev/null; for g in $(orphans); do kill -KILL -$g 2>/dev/null; done; }
log "run1b: waiting for run.sh to finish"
until grep -q "CET 20[0-9][0-9] driver finished$" "$L/driver.log"; do sleep 30; done
cd "$C" || exit 1
unset C10LP_ENTRY71; export C10LP_GOALD=1
[ -e "$RES4" ] && { log "run1b: $RES4 present"; exit 1; }
python3 $D/sv263_v2.py --boxes $D/boxes263_v2.json > $D/boxes263_v2.txt
python3 -c "import json;a=json.load(open('$D/boxes263.json'));b=json.load(open('$D/boxes263_v2.json'));assert all(a[k]==b[k] for k in a)" || { log "run1b: box lists of groups 1-3 changed"; exit 1; }
cp $D/sv263_v2.py $D/sv263.py; cp $D/cov263_v2.py $D/cov263.py; cp $D/boxes263_v2.json $D/boxes263.json; cp $D/boxes263_v2.txt $D/boxes263.txt
cp $D/sv263.py $D/cov263.py $D/boxes263.json $D/run1b.sh "$RD/"
log "run1b: wrapper + box lists updated (edge1b: $(grep edge1b $D/boxes263.txt))"
J=10; [ "$(mem)" -lt 14 ] && J=6
t1=$(date +%s); lo=$(mem); NOTE=""
log "edge1b start (--jobs $J, timeout ${TO}s, MemAvailable $(mem) GB)"
while :; do
  env C10LP_SEED_EARLY=6 C10LP_OUT_REGION=1,1,40,28 SV_RES=$RES4 setsid python3 $D/sv263.py edge1b 100 183300 --jobs $J --regions 6 >> "$L/sv_edge1b.log" 2>&1 &
  pid=$! why=""
  while kill -0 $pid 2>/dev/null; do sleep 20; m=$(mem); [ "$m" -lt "$lo" ] && lo=$m
    if [ $(( $(date +%s) - t1 )) -ge $TO ]; then log "edge1b: timeout ${TO}s"; NOTE="$NOTE edge1b stopped at its ${TO}s timeout at $(date +%H:%M)."; stopall $pid; why=""; break 2; fi
    if [ $J -gt 6 ] && [ "$m" -lt 10 ]; then why="lower"; elif [ $J = 6 ] && [ "$m" -lt 8 ]; then why="pause"; fi
    [ -n "$why" ] && { log "edge1b: MemAvailable $m GB at --jobs $J: $why"; stopall $pid; break; }
  done
  wait $pid; brc=$?
  [ -z "$why" ] && break
  if [ "$why" = lower ]; then J=6; NOTE="$NOTE edge1b restarted at --jobs 6 at $(date +%H:%M)."
  else NOTE="$NOTE edge1b paused at $(date +%H:%M)"; until [ "$(mem)" -ge 14 ]; do sleep 60; done; NOTE="$NOTE, resumed $(date +%H:%M)."; fi
  log "edge1b restart: --jobs $J"
done
dt=$(( $(date +%s)-t1 )); log "edge1b rc=${brc:-124} (${dt}s, final --jobs $J)"
find /tmp -maxdepth 1 -name 'alt0[0-9][0-9][0-9]_*.dir' -user "$(id -un)" -mmin +120 -exec rm -rf {} +
[ -f $RES4 ] && cp $RES4 "$RD/"
FC=$(python3 -c "import json;r=json.load(open('$RES4'));print(' '.join(sorted(k for k,v in r.items() if v.get('certified') and v.get('false_certificate'))))" 2>/dev/null)
COV=$(python3 $D/cov263.py $RES1 $RES2 $RES3 $RES4 2>&1)
{ echo; echo "## Group 1b: inside pclass's edge band (added at the coordinator's request, 2026-12-23 ~17:25)"; echo
  echo "Group 1's entered switches all targeted pclass \"interior\" (mapping/indegree.pclass counts only x <= 1, x >= 38, y <= 1, y >= 25 as edge; many cells of group 1's boxes, X2-4 / X37 / Y2-3, are interior). Group 1b: 100 wd designs, seeds 183300+, boxes entirely inside that band: \`$(grep edge1b $D/boxes263.txt)\` (the usual 3x2 / 2x3 / 4x3 / 3x4 in X38-40 and Y25-28, plus 1x3..1x6 in column X1 and 3x1..6x1 in row Y1, where a 2-wide box would leave the band). sv263.py and cov263.py were extended for it (run.sh had finished; the edge / hole / m9k lists are unchanged, checked), boxes263.json now holds all four lists; driver run1b.sh."; echo
  echo "\`C10LP_SEED_EARLY=6 C10LP_OUT_REGION=1,1,40,28 SV_RES=$RES4 python3 sv263.py edge1b 100 183300 --jobs 10 --regions 6\`: rc ${brc:-124}, $((dt/60)) min (timeout ${TO} s = 2x group 1), final --jobs $J, lowest MemAvailable $lo GB.${NOTE}"; echo
  echo "\`$(summ $RES4)\`"; echo; echo "False certificates in group 1b: ${FC:-none}."; echo
  echo "Per group, all four (certified designs; entered switches = keys of out/entry71_codes.json in the design's recorded switches; target pclass = mapping/indegree.pclass of the switch's target node):"; echo
  echo "$COV"; echo; echo "Done (with group 1b) $(date '+%F %H:%M')."; } >> "$R"
if [ -n "$FC" ]; then push "r3-263: ALERT false certificate in group 1b: $FC; Done (with group 1b)"; else push "r3-263: Done (with group 1b)"; fi
log "run1b finished"
