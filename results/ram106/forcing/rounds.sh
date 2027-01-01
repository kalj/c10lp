#!/bin/bash
# #106 forcing run (Tycho 1 Jan ~14:30): research/106-multi c51f5f7 (prefer fix 7f7301b: listed switches cheap, all other switches into a RAM's lines
# 20x a line's delay), C10LP_RAM_UNSEEN=1 everywhere (strict-db, sdecode, fingerprint, runs), C10LP_PREFER = all 383 unused RAM entry switches
# (prefer_r1.json); fresh worktree c10lp-frc, nextpnr-frc = a copy of nextpnr-mv106 (binary ee1851ea). Up to 3 rounds of 60 romval designs:
# 20 RV_RAM, 20 RV_RAM RV_COMB, 20 RV_RAM RV_SHALLOW (--jobs 10); after each round the switches seen by identical designs leave the list and
# strict-db + sdecode are rebuilt. Stop: first certified design that differs (DIFFERENT, or identical False with every branch honoured), or a
# round adding fewer than 10 new switches. STOP file in frc-run = stop.
set -u
W=/home/kalle/claude-c10lp-workdir; R=$W/frc-run; C=$W/c10lp-frc; L=$R/logs; N=$W/nextpnr-frc; WANT=ee1851ea4d63ea74
log() { echo "$(date '+%F %T') $*" >> $L/driver.log; }
bins() { echo "build $(sha256sum $N/build/nextpnr-himbaechel | cut -c1-16) build-strict $(sha256sum $N/build-strict/nextpnr-himbaechel | cut -c1-16)"; }
for d in $C $N; do [ -e $d ] && { log "$d exists: STOP"; exit 1; }; done
git -C $W/c10lp worktree add -q --detach $C c51f5f79 || { log "worktree add failed"; exit 1; }
cd $C; n=0; while read f; do [ -e $f ] && continue; [ -e $W/c10lp/$f ] || continue; mkdir -p $(dirname $f); cp -p $W/c10lp/$f $f && n=$((n+1)); done < $W/fill-run/copy.txt
log "worktree at $(git rev-parse --short HEAD), $n inputs; git status: $(git status --porcelain | wc -l) lines"
[ -z "$(git status --porcelain)" ] || { log "git status not clean"; exit 1; }
cp -rp $W/nextpnr-mv106 $N && cp -p $N/build/nextpnr-himbaechel $N/build-strict/nextpnr-himbaechel || { log "nextpnr copy failed"; exit 1; }
diff -rq $C/nextpnr/uarch $N/himbaechel/uarch/c10lp > /dev/null || { log "uarch differs from the worktree's"; exit 1; }
log "nextpnr-frc: $(bins); uarch = the worktree's"
[ "$(bins)" = "build $WANT build-strict $WANT" ] || { log "binary not $WANT"; exit 1; }
export NEXTPNR_DIR=$N C10LP_GOALD=1 C10LP_RAM106=1 C10LP_RAM_UNSEEN=1 RV_RAM=1; unset C10LP_RIM_RULE RV_MULTI RV_COMB RV_NARROW RV_SHALLOW RV_MIX RV_PARTIAL RV_UNREAD RV_GATED
db() {  # build strict-db, sdecode and check the fingerprint for the current C10LP_PREFER
  make strict-db NEXTPNR_DIR=$N > $L/strictdb_$1.log 2>&1 || { log "strict-db failed ($1)"; return 1; }
  [ "$(bins)" = "build $WANT build-strict $WANT" ] || { log "binary not $WANT after strict-db"; return 1; }
  C10LP_STRICT=1 JOBS=8 python3 flow/sdecode.py build > $L/sdecode_$1.log 2>&1 || { log "sdecode failed ($1)"; return 1; }
  FP=$(C10LP_STRICT=1 python3 -c "import sys;sys.path[:0]=['lib'];import tablefp as T;print(T.fingerprint())")
  FPF=$(python3 -c "import json;print(json.load(open('out/chipdb-strict.bba.fp'))['tables'])")
  log "$1: $(python3 -c "import json;print(len(json.load(open('$C10LP_PREFER'))))") listed; sdecode $(tail -1 $L/sdecode_$1.log | cut -c1-60); tables $FP .fp $FPF; git status $(git status --porcelain | wc -l) lines"
  [ "$FP" = "$FPF" ] || { log "fingerprint mismatch ($1)"; return 1; }; }
false_rec() { python3 -c "
import json,sys
try: d=json.load(open('$1'))
except Exception: sys.exit()
print(' '.join(k for k,v in d.items() if v.get('certified') and v.get('identical') is False and (v.get('honoured') or [0,1])[0]==(v.get('honoured') or [0,1])[1]))"; }
runval() {  # N SEED0 RES LOG
  log "start $1 from $2 --jobs 10, RV_RES=$3 (PREFER=$(basename $C10LP_PREFER) RV_COMB=${RV_COMB:-} RV_SHALLOW=${RV_SHALLOW:-})"
  RV_RES=$3 setsid bash -c "exec timeout 21600 python3 -u mapping/romval.py $1 $2 --jobs 10" > $4 2>&1 & P=$!
  nc=0
  while kill -0 $P 2>/dev/null; do sleep 20
    F=$(false_rec $3)
    if grep -q "certified, DIFFERENT" $4 || [ -n "$F" ]; then log "STOP RULE: $(grep 'certified, DIFFERENT' $4 | head -1) $F"; touch $R/FALSE; kill -TERM -$P; fi
    n=$(grep -c "certified, not compared" $4); [ $n -gt $nc ] && { log "NOTCOMPARED: $(grep 'certified, not compared' $4 | sed -n "$((nc+1)),${n}p" | tr '\n' ';')"; nc=$n; }
    m=$(awk '/MemAvailable/{print int($2/1048576)}' /proc/meminfo); [ $m -lt 10 ] && { log "MemAvailable $m GB: stopping"; kill -TERM -$P; }
    [ -f $R/STOP ] && { log "STOP file"; kill -TERM -$P; rm -f $R/STOP; }
  done
  wait $P; rc=$?; log "romval rc=$rc: $(grep -a 'designs,' $4 | tail -1)"; return $rc; }
for r in 1 2 3; do
  export C10LP_PREFER=$R/prefer_r$r.json
  db r$r || break
  for f in out/frc_r${r}a.json out/frc_r${r}b.json out/frc_r${r}c.json; do [ -e $f ] && { log "$f exists: not fresh"; touch $R/done; exit 1; }; done
  runval 20 $((900000 + r*1000)) out/frc_r${r}a.json $L/r${r}a.log; [ -f $R/FALSE ] && break
  RV_COMB=1 runval 20 $((900300 + r*1000)) out/frc_r${r}b.json $L/r${r}b.log; [ -f $R/FALSE ] && break
  RV_SHALLOW=1 runval 20 $((900600 + r*1000)) out/frc_r${r}c.json $L/r${r}c.log; [ -f $R/FALSE ] && break
  python3 $R/yield2.py $C10LP_PREFER $R/prefer_r$((r+1)).json out/frc_r${r}a.json out/frc_r${r}b.json out/frc_r${r}c.json > $R/yield_r$r.txt 2>&1
  log "ROUND $r: $(tail -1 $R/yield_r$r.txt)"
  nn=$(tail -1 $R/yield_r$r.txt | awk '{print $2}'); [ -n "$nn" ] && [ "$nn" -ge 10 ] 2>/dev/null || { log "round $r added ${nn:-?} (< 10): stop"; break; }
done
log "driver finished"; touch $R/done
