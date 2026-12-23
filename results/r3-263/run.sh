#!/bin/bash
# r3-263 (coordinator message 2026-12-23 ~16:40, Kepler's condition b): validation aimed at the positions r3-262 barely reached, at
# 819f6ad (#71 entry on by default in goal D), default settings (C10LP_GOALD=1, no C10LP_ENTRY71 override), on the SHARED strict
# build rebuilt by setup.sh (tables 65f862128687817a, strict 560,158; the filler moved to 819f6ad on it). Three groups of 100 small
# whole-die designs (default SV_MAXREG), each with its own box list (sv263.py: strictval's one()/run_design()/summary() unchanged,
# boxes per group, SV_SPREAD-style rotation, C10LP_OUT_REGION=1,1,40,28 as r3-262): edge from 183000, hole from 183100, m9k from
# 183200; --jobs 10 --regions 6. Group 1's timeout 60 min; the other two 2x group 1's measured time (at least 20 min). Same checks
# as bl1 / r3-262 (certified, decoded, equivalent, Quartus cross-check bit-identical incl. the header sum). Per group: certified,
# identical, false, entered switches used (count and per target pclass, mapping/indegree.pclass). Results to the c10lp repo,
# branch results, results/r3-263/ (with sv263.py, cov263.py, boxes263.json, run.sh, setup.sh).
set -u
W=/home/kalle/claude-c10lp-workdir; C=$W/c10lp-r3-263; Q=$W/c10lp-results
D=$W/r3-263-run; L=$D/logs; RD=$Q/results/r3-263; R=$RD/report.md; COMMIT=819f6ad; SHA0=ac8afd0484db4bb8
DB=$W/nextpnr/build-strict/share/himbaechel/c10lp/chipdb-10CL016.bin
TXT=$D/val263.txt
RES1=out/strictval_goald_benny_r263_edge.json; RES2=out/strictval_goald_benny_r263_hole.json; RES3=out/strictval_goald_benny_r263_m9k.json
log() { echo "$(date) $*" >> "$L/driver.log"; }
push() {
  ( cd "$Q" || exit
    git add results/r3-263 && git -c user.name="c10lp worker" -c user.email="$(git -C $W/c10lp-queue config user.email)" commit -qm "$1

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_01EsqNNyfVZs1Y2vLbEkpobG"
    for i in 1 2 3; do git pull -q --rebase origin results && git push -q origin HEAD:results && exit 0; sleep 10; done
    exit 1 ) || log "PUSH FAILED: $1"
}
clean_tmp() {
  local n; n=$(find /tmp -maxdepth 1 -name 'alt0[0-9][0-9][0-9]_*.dir' -user "$(id -un)" -mmin +120 | wc -l)
  find /tmp -maxdepth 1 -name 'alt0[0-9][0-9][0-9]_*.dir' -user "$(id -un)" -mmin +120 -exec rm -rf {} +
  log "cleaned $n old /tmp/alt0NNN_*.dir"
}
summ() { ( cd "$C" && SV_RES="$1" C10LP_GOALD=1 python3 mapping/strictval.py --summary 2>&1 | tail -1 | sed 's/|/\\|/g' | cut -c1-400 ); }
cnt() { python3 -c "import json;print(len(json.load(open('$C/$1'))))" 2>/dev/null || echo 0; }
falses() { for f in $RES1 $RES2 $RES3; do python3 -c "import json;r=json.load(open('$C/$f'));print(' '.join(sorted(k for k,v in r.items() if v.get('certified') and v.get('false_certificate'))))" 2>/dev/null; done | tr '\n' ' '; }
wholeonly() { python3 -c "import json;import os;r={};[r.update(json.load(open(f))) for f in ('$C/$RES1','$C/$RES2','$C/$RES3') if os.path.exists(f)];x=r['$1'].get('xcheck',{});h=x.get('honoured');print('whole-file-only (header sum?)' if h and h[0]==h[1] and x.get('core_differing') in (0,1) and x.get('periphery')==0 else 'core/periphery differ: '+json.dumps(x))" 2>/dev/null; }
mem() { awk '/MemAvailable/ {print int($2/1048576)}' /proc/meminfo; }
sha() { sha256sum $DB | cut -c1-16; }
mkdir -p "$L"; log "start"
cd "$Q" && git pull -q --rebase origin results
mkdir -p "$RD"; cd "$C" || exit 1
[ "$(git rev-parse --short=7 HEAD)" = $COMMIT ] || { log "worktree not at $COMMIT"; exit 1; }
[ -f $D/STRICTDB_DONE ] || { log "no STRICTDB_DONE"; exit 1; }
[ "$(sha)" = $SHA0 ] || { log "shared chipdb $(sha) != $SHA0"; exit 1; }
for f in $RES1 $RES2 $RES3; do [ -e "$f" ] && { log "old results $f present"; exit 1; }; done
unset C10LP_ENTRY71; export C10LP_GOALD=1
python3 $D/sv263.py --boxes $D/boxes263.json > $D/boxes263.txt
cp $D/sv263.py $D/cov263.py $D/boxes263.json $D/run.sh $D/setup.sh "$RD/"
t0=$(date +%s)
cat > "$R" <<EOR
# r3-263: #71 entry on by default, validation aimed by position (host benny)

Started $(date '+%F %H:%M' -d @$t0) in its own checkout ../c10lp-r3-263 (git worktree, detached at \`$COMMIT\`), default settings (\`C10LP_GOALD=1\`, no \`C10LP_ENTRY71\` override, so the entry is on). Small gitignored inputs copied from ../c10lp/out with \`cp -p\` (out/exist_routed.json from ../c10lp-r3-180).

Setup (setup.sh, 16:45-16:47): the filler was stopped (fill-run/STOP, 16:43; its partial batches A 621, C 768, D 862 ended with rc=143), then \`make strict-db\` into the shared ../nextpnr build-strict (chipdb-10CL016.bin sha256 prefix \`$SHA0\`), tables fingerprint \`65f862128687817a\` checked against \`tablefp.fingerprint()\`, \`JOBS=8 python3 flow/sdecode.py build\`: \`$(cut -c1-120 "$TXT")\`. The filler then moved to $COMMIT on this build (fill-run/move263, run60-63) and runs next to this batch at nice 19.

Region per design: strictval.py has no option for these positions (SV_REGIONS only accepts boxes of out/regionscore_goald.json, which covers X1-19 / Y1-17; SV_GRID_X filters columns only), so with the coordinator's OK a wrapper, \`sv263.py\` (in this directory), hands each design an explicit box list and otherwise calls strictval's own \`one()\` / \`run_design()\` / \`summary()\` unchanged. Box lists: \`boxes263.json\` ($(tr '\n' ';' < $D/boxes263.txt)); definitions in sv263.py's docstring. Each design's list is rotated as SV_SPREAD=1 does and pick() takes the first 6 small boxes (3x2 / 2x3), then 2 big ones (4x3 / 3x4); logic in the box, output LE anywhere (\`C10LP_OUT_REGION=1,1,40,28\`, as r3-262).

1. edge: \`C10LP_SEED_EARLY=6 C10LP_OUT_REGION=1,1,40,28 SV_RES=$RES1 python3 sv263.py edge 100 183000 --jobs 10 --regions 6\`
2. hole: the same with \`hole 100 183100\`, \`SV_RES=$RES2\`
3. m9k: the same with \`m9k 100 183200\`, \`SV_RES=$RES3\`

Group 1's timeout 60 min, the other two 2x group 1's time (at least 20 min). --jobs 10, restarted at --jobs 6 if MemAvailable falls below 10 GB, paused below 8 GB at --jobs 6 (designs already recorded are skipped). The whole-file cross-check covers the 32 header-sum bits (#70).

| time | group | designs done | summary |
|---|---|---|---|
EOR
push "r3-263: started"
touch "$D/RUNNING"; : > "$D/alerted"; echo edge > "$D/current"
( last=$(date +%s)
  while sleep 300; do
    [ -f "$D/RUNNING" ] || exit
    new=""
    for d in $(falses); do grep -qx "$d" "$D/alerted" && continue; echo "$d" >> "$D/alerted"; new="$new $d"; done
    if [ -n "$new" ] || [ $(( $(date +%s) - last )) -ge 3600 ]; then
      cur=$(cat "$D/current"); case $cur in edge) r=$RES1;; hole) r=$RES2;; *) r=$RES3;; esac
      for f in $RES1 $RES2 $RES3; do [ -f "$C/$f" ] && cp "$C/$f" "$RD/"; done
      echo "| $(date '+%m-%d %H:%M') | $cur | $(cnt $r) / 100 | \`$(summ $r)\` |" >> "$R"
      if [ -n "$new" ]; then
        for d in $new; do echo -e "\n**False certificate $d** ($(date '+%F %H:%M')), $(wholeonly $d): \`$(grep -h "^$d:" "$L"/sv_*.log | cut -c1-300)\`" >> "$R"; done
        push "r3-263: ALERT false certificate:$new"; log "alert:$new"
      else
        clean_tmp; push "r3-263: hourly ($(date +%H:%M))"
      fi
      last=$(date +%s)
    fi
  done ) &
PP=$!
orphans() { ps -eo pid,ppid,pgid,args | awk -v p="V=$C/out/rd" '$2==1 && $4=="make" && $5=="design" && index($0,p) {print $3}' | sort -u; }
stopall() { kill -TERM -$1 2>/dev/null; sleep 5; for g in $(orphans); do kill -TERM -$g 2>/dev/null; done; sleep 10
  kill -KILL -$1 2>/dev/null; for g in $(orphans); do kill -KILL -$g 2>/dev/null; done; }
NOTE=""; lo=$(mem)
# batch NAME LOG JOBS GROUP N START TIMEOUT env...
batch() {
  local name=$1 lg=$2 J=$3 grp=$4 n=$5 s=$6 TO=$7; shift 7
  [ "$(mem)" -lt 14 ] && J=6
  local t1; t1=$(date +%s); log "$name start (--jobs $J, timeout ${TO}s, MemAvailable $(mem) GB, chipdb $(sha))"
  while :; do
    env "$@" setsid python3 $D/sv263.py $grp $n $s --jobs $J --regions 6 >> "$lg" 2>&1 &
    local pid=$! why=""
    while kill -0 $pid 2>/dev/null; do sleep 20; local m; m=$(mem); [ "$m" -lt "$lo" ] && lo=$m
      if [ $(( $(date +%s) - t1 )) -ge $TO ]; then log "$name: timeout ${TO}s"; NOTE="$NOTE $name stopped at its ${TO}s timeout at $(date +%H:%M)."; stopall $pid; why=""; brc=124; break 2; fi
      if [ $J -gt 6 ] && [ "$m" -lt 10 ]; then why="lower"; elif [ $J = 6 ] && [ "$m" -lt 8 ]; then why="pause"; fi
      [ -n "$why" ] && { log "$name: MemAvailable $m GB at --jobs $J: $why"; stopall $pid; break; }
    done
    wait $pid; brc=$?
    [ -z "$why" ] && break
    if [ "$why" = lower ]; then J=6; NOTE="$NOTE $name restarted at --jobs 6 at $(date +%H:%M) (MemAvailable below 10 GB)."
    else NOTE="$NOTE $name paused at $(date +%H:%M) (MemAvailable below 8 GB at --jobs 6)"; until [ "$(mem)" -ge 14 ]; do sleep 60; done; NOTE="$NOTE, resumed $(date +%H:%M)."; fi
    log "$name restart: --jobs $J"
  done
  bdt=$(( $(date +%s)-t1 )); bJ=$J
  log "$name rc=$brc (${bdt}s, final --jobs $J)"
}
E="C10LP_SEED_EARLY=6 C10LP_OUT_REGION=1,1,40,28"
batch edge "$L/sv_edge.log" 10 edge 100 183000 3600 $E SV_RES=$RES1
rc1=$brc; dt1=$bdt; J1=$bJ; tail -2 "$L/sv_edge.log" >> "$TXT"
echo "| $(date '+%m-%d %H:%M') | edge | $(cnt $RES1) / 100 | \`$(summ $RES1)\` |" >> "$R"
TO2=$(( 2*dt1 )); [ $TO2 -lt 1200 ] && TO2=1200
log "groups 2-3 timeout ${TO2}s (2x group 1's ${dt1}s)"
for f in $RES1; do cp "$C/$f" "$RD/"; done; push "r3-263: group edge done ($(cnt $RES1) designs)"
echo hole > "$D/current"
batch hole "$L/sv_hole.log" 10 hole 100 183100 $TO2 $E SV_RES=$RES2
rc2=$brc; dt2=$bdt; J2=$bJ; tail -2 "$L/sv_hole.log" >> "$TXT"
echo "| $(date '+%m-%d %H:%M') | hole | $(cnt $RES2) / 100 | \`$(summ $RES2)\` |" >> "$R"
echo m9k > "$D/current"
batch m9k "$L/sv_m9k.log" 10 m9k 100 183200 $TO2 $E SV_RES=$RES3
rc3=$brc; dt3=$bdt; J3=$bJ; tail -2 "$L/sv_m9k.log" >> "$TXT"
rm -f "$D/RUNNING"; kill $PP 2>/dev/null
clean_tmp
SHA1=$(sha)
cp "$TXT" "$RD/"; PJ=" val263.txt"
for f in $RES1 $RES2 $RES3; do [ -f "$f" ] && { cp "$f" "$RD/"; PJ="$PJ $(basename $f)"; }; done
NEWF=""
for d in $(falses); do grep -qx "$d" "$D/alerted" || { echo "$d" >> "$D/alerted"; NEWF="$NEWF $d"; echo -e "\n**False certificate $d**, $(wholeonly $d): \`$(grep -h "^$d:" "$L"/sv_*.log | cut -c1-300)\`" >> "$R"; }; done
FC=$(falses | xargs)
COV=$(python3 $D/cov263.py $RES1 $RES2 $RES3 2>&1)
log "coverage done"
{ echo "| $(date '+%m-%d %H:%M') | m9k | $(cnt $RES3) / 100 | \`$(summ $RES3)\` |"
  echo; echo "| group | rc | time | final --jobs |"; echo "|---|---|---|---|"
  echo "| edge (183000) | $rc1 | $((dt1/60)) min | $J1 |"
  echo "| hole (183100) | $rc2 | $((dt2/60)) min | $J2 |"
  echo "| m9k (183200) | $rc3 | $((dt3/60)) min | $J3 |"
  echo; echo "Lowest MemAvailable $lo GB.${NOTE} False certificates: ${FC:-none}. Shared chipdb sha256 prefix at the end: $SHA1 (start $SHA0)."
  for g in edge hole m9k; do case $g in edge) rc=$rc1;; hole) rc=$rc2;; *) rc=$rc3;; esac
    [ $rc -ne 0 ] && { echo; echo "$g log tail:"; echo '```'; tail -15 "$L/sv_$g.log" | cut -c1-300; echo '```'; }; done
  echo; echo "Per group (certified designs; entered switches = keys of out/entry71_codes.json in the design's recorded switches; target pclass = mapping/indegree.pclass of the switch's target node):"; echo
  echo "$COV"
  echo; echo "\`val263.txt\`:"; echo '```'; cut -c1-600 "$TXT"; echo '```'
  echo; echo "Pushed:$PJ, sv263.py, cov263.py, boxes263.json, run.sh, setup.sh. Bitstreams and per-design files stay in ../c10lp-r3-263/out/sv on benny. Tracked changes left in the worktree: $(git status --porcelain --untracked-files=no | tr '\n' ' ')"
  echo; echo "Done $(date '+%F %H:%M')."; } >> "$R"
if [ -n "$NEWF" ]; then push "r3-263: ALERT false certificate:$NEWF; Done"; else push "r3-263: Done"; fi
log "driver finished"
