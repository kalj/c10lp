#!/bin/bash
# ev1 = Tycho 31 Dec: validate the combined edge C4 entry (#74; rows 0, 1, 15, 20; 25,669 switches) with ~1,000 fresh
# designs. Worktree c10lp-ev1 at cf46e53 (research/106-outputs), own nextpnr copy nextpnr-ev1 (cp -rp of nextpnr-f1;
# never the shared build-strict), inputs from ../c10lp per copy.txt. Entry built by hand before this driver
# (mapping/entryedge.py, sha256 entry74_codes 1e221df2d4f77d06, keys e0e47c13f5b92751: as Tycho's).
# Flags C10LP_GOALD=1 C10LP_ENTRY74=1, C10LP_PREFER = the entry's hops not yet in this run's routes.
# Strictval: SV_GRID=8,4 SV_SPREAD=1 C10LP_STRICTPLACE=1 SV_MAXREG=60 --regions 3, half SV_GRID_Y=1,2 (rows 0-5),
# half SV_GRID_Y=13,20 (rows 13-23), seeds from 270000. Timing round 10+10, then 2 batches of 250+250; the prefer list
# (and sdecode + strict-db) rebuilt between the batches. Watchdog: stop on any certified design not equivalent, or
# certified and not identical (unless the cross-check build failed: unverified); time-outs are not a stop.
set -u
W=/home/kalle/claude-c10lp-workdir; C=$W/c10lp-ev1; D=$W/ev1-run; L=$D/logs; R=$W/c10lp-results; NP=$W/nextpnr-ev1
log() { echo "$(date '+%F %T') $*" >> $L/driver.log; }
memav() { awk '/MemAvailable/{print int($2/1048576)}' /proc/meminfo; }
fin() { log "driver finished"; touch $D/all.done; exit ${1:-0}; }
mkdir -p $L
[ -f $W/HOLD ] && { log "HOLD exists: STOP"; fin 1; }
cd $C || fin 1
[ "$(git rev-parse --short HEAD)" = cf46e53 ] || { log "STOP: not at cf46e53"; fin 1; }
export C10LP_GOALD=1 C10LP_ENTRY74=1 NEXTPNR_DIR=$NP; unset C10LP_RIM_RULE C10LP_ENTRY56 C10LP_ENTRY106 C10LP_FUZZ_ALLSLOTS
prefer() {   # $1 = out file: the entry's hops minus the routed switches of this run's results so far
  python3 - "$1" $D/res_*.json <<'EOF'
import json, sys, os
codes = json.load(open("out/entry74_codes.json")); hops = {h for h in codes if "->" in h}
seen = set()
for f in sys.argv[2:]:
    if os.path.exists(f):
        for e in json.load(open(f)).values(): seen |= set(e.get("routed switches") or [])
p = sorted(hops - seen); json.dump(p, open(sys.argv[1], "w"))
print(len(hops), "entry hops,", len(hops & seen), "seen in routes so far,", len(p), "preferred")
EOF
}
dbs() {   # $1 = tag: sdecode build, walk cross-check, strict db, fingerprint check, chipdb, examples
  JOBS=8 python3 flow/sdecode.py build > $L/sdecode_$1.log 2>&1 || { log "STOP: sdecode build failed ($1)"; fin 1; }
  log "sdecode ($1): $(tail -1 $L/sdecode_$1.log | cut -c1-110)"
  python3 flow/walk_crosscheck.py > $L/walk_$1.log 2>&1 || { log "STOP: walk_crosscheck failed ($1): $(tail -1 $L/walk_$1.log | cut -c1-120)"; fin 1; }
  log "walk_crosscheck ($1): $(tail -1 $L/walk_$1.log | cut -c1-120)"
  make strict-db NEXTPNR_DIR=$NP > $L/strictdb_$1.log 2>&1 || { log "STOP: strict-db failed ($1)"; fin 1; }
  FP=$(C10LP_STRICT=1 python3 -c "import sys;sys.path[:0]=['lib'];import tablefp as T;print(T.fingerprint())")
  FPF=$(python3 -c "import json;print(json.load(open('out/chipdb-strict.bba.fp'))['tables'])")
  DB=$(sha256sum $NP/build-strict/share/himbaechel/c10lp/chipdb-10CL016.bin | cut -c1-16)
  log "strict-db ($1): chipdb $DB, tables $FP, .fp $FPF"
  [ "$FP" = "$FPF" ] || { log "STOP: fingerprint mismatch ($1)"; fin 1; }
  make chipdb NEXTPNR_DIR=$NP > $L/chipdb_$1.log 2>&1 || { log "STOP: make chipdb failed ($1)"; fin 1; }
  python3 flow/examples_check.py > $L/examples_$1.log 2>&1; erc=$?
  log "examples_check ($1) rc=$erc: $(grep -E 'examples \(goald\)' $L/examples_$1.log | tail -1)"
  [ $erc = 0 ] || log "examples_check ($1) differs: recorded, not a stop (the expected hashes are the default mode's; C10LP_ENTRY74 + PREFER move the routes; 1st start stopped here 03:11)"
}
bad() { python3 - $D/res_*.json <<'EOF'
import json, sys, os
out = []
for f in sys.argv[1:]:
    if not os.path.exists(f): continue
    try: d = json.load(open(f))
    except Exception: continue
    for k, e in d.items():
        if e.get("certified") and (e.get("equivalent") is False or e.get("false_certificate") or (e.get("identical") is False and not e.get("unverified"))): out.append(k)
print(" ".join(out))
EOF
}
PIDS=""
stopall() { for p in $PIDS; do kill -TERM -$p 2>/dev/null; done; sleep 5
  for g in $(ps -eo pgid,ppid,args | awk '$2==1 && $0 ~ /make design/ && $0 ~ /c10lp-ev1/{print $1}' | sort -u); do kill -TERM -$g; done; }
batch() {   # $1 tag, $2 n per half, $3 seed rows 0-5, $4 seed rows 13-23, $5 timeout s
  PIDS=""
  setsid bash -c "exec env SV_GRID=8,4 SV_GRID_Y=1,2 SV_SPREAD=1 C10LP_STRICTPLACE=1 SV_MAXREG=60 SV_RES=$D/res_$1_low.json timeout $5 python3 -u mapping/strictval.py $2 $3 --jobs 10 --regions 3" > $L/$1_low.log 2>&1 & PIDS="$PIDS $!"
  setsid bash -c "exec env SV_GRID=8,4 SV_GRID_Y=13,20 SV_SPREAD=1 C10LP_STRICTPLACE=1 SV_MAXREG=60 SV_RES=$D/res_$1_mid.json timeout $5 python3 -u mapping/strictval.py $2 $4 --jobs 10 --regions 3" > $L/$1_mid.log 2>&1 & PIDS="$PIDS $!"
  log "batch $1: $2 + $2 designs (rows 0-5 from $3, rows 13-23 from $4), --jobs 10 each, timeout $5 s; PGIDs$PIDS"
  local t0=$(date +%s) mmin=99
  while true; do
    alive=0; for p in $PIDS; do kill -0 $p 2>/dev/null && alive=1; done; [ $alive = 0 ] && break
    sleep 30; m=$(memav); [ $m -lt $mmin ] && mmin=$m
    B=$(bad); if [ -n "$B" ] || grep -qE 'equivalent False|false certificates [1-9]' $L/$1_low.log $L/$1_mid.log; then
      log "CERTIFIED BUT NOT IDENTICAL / NOT EQUIVALENT: stopping ($B)"; touch $D/FALSE; stopall; fin 2; fi
    [ $m -lt 10 ] && { log "MemAvailable $m GB < 10: stopping"; stopall; }
    [ -f $W/HOLD ] && { log "HOLD appeared: stopping"; stopall; fin 1; }
    [ -f $D/STOP ] && { log "STOP file: stopping"; stopall; rm -f $D/STOP; fin 1; }
  done
  sleep 5; for g in $(ps -eo pgid,ppid,args | awk '$2==1 && $0 ~ /make design/ && $0 ~ /c10lp-ev1/{print $1}' | sort -u); do kill -TERM -$g; done
  ELAPSED=$(( $(date +%s) - t0 ))
  log "batch $1 done in $ELAPSED s, MemAvailable min $mmin GB; low: $(grep 'fresh designs' $L/$1_low.log | tail -1)"
  log "batch $1 mid: $(grep 'fresh designs' $L/$1_mid.log | tail -1)"
}
# setup
log "ev1 start at $(git rev-parse --short HEAD); NEXTPNR_DIR=$NP"
export C10LP_PREFER=$D/prefer1.json; log "prefer 1: $(prefer $C10LP_PREFER)"
if [ "${EV1_SKIP_DB1:-0}" = 1 ] && [ "$(C10LP_STRICT=1 python3 -c "import sys;sys.path[:0]=['lib'];import tablefp as T;print(T.fingerprint())")" = "$(python3 -c "import json;print(json.load(open('out/chipdb-strict.bba.fp'))['tables'])")" ]; then
  log "restart: db 1 already built (fingerprint matches .fp: $(python3 -c "import json;print(json.load(open('out/chipdb-strict.bba.fp'))['tables'])")), chipdb done 03:07"
else dbs 1; fi
# timing round: 10 + 10 designs from 270000 / 270010, generous timeout
batch t 10 270000 270010 7200
T=$ELAPSED; TO=$(( T * 25 * 2 )); [ $TO -lt 3600 ] && TO=3600
log "timing: 10+10 designs in $T s -> expected about $(( T * 25 )) s per batch of 250+250; timeout $TO s"
batch b1 250 270020 270270 $TO
export C10LP_PREFER=$D/prefer2.json; log "prefer 2: $(prefer $C10LP_PREFER)"
dbs 2
batch b2 250 270520 270770 $TO
log "all batches done"
fin 0
