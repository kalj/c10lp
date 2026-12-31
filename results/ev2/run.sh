#!/bin/bash
# ev2 = Tycho 31 Dec: validate the edge C4 entry as committed on research/74-edge3 04ac351 (29,461 switches, sha of the
# sorted names d5b317beecbe1382; master merged, complete equivalence proof). Step 1 (companion scan + rate test) clean for
# the 29,461 before this driver; the 14 switches the entry opens are NOT in the prefer list (any design using one is reported).
# Worktree c10lp-ev2 (fresh, inputs per copy.txt), own nextpnr copy nextpnr-ev2 (cp -rp of nextpnr-f1).
# Flags C10LP_GOALD=1 C10LP_ENTRY74=1, C10LP_ENTRY106 unset; C10LP_PREFER = entry hops not yet in this run's routes.
# Order: rd270156 with its old settings (must be identical to Quartus's or not certified), timing 10+10, b1 250+250
# (rows 0-5 / rows 13-23), prefer + tables rebuilt, b2 250+250, b3 150 at the top rows (SV_GRID_Y=25,25: rows 25-28).
# Seeds from 280000. Watchdog: certified and not identical with every branch honoured, or not equivalent = stop everything.
set -u
W=/home/kalle/claude-c10lp-workdir; C=$W/c10lp-ev2; D=$W/ev2-run; L=$D/logs; NP=$W/nextpnr-ev2; COMMIT=04ac351
log() { echo "$(date '+%F %T') $*" >> $L/driver.log; }
memav() { awk '/MemAvailable/{print int($2/1048576)}' /proc/meminfo; }
fin() { log "driver finished"; touch $D/all.done; exit ${1:-0}; }
mkdir -p $L
[ -f $W/HOLD ] && { log "HOLD exists: STOP"; fin 1; }
cd $C || fin 1
[ "$(git rev-parse --short HEAD)" = $COMMIT ] || { log "STOP: not at $COMMIT"; fin 1; }
export C10LP_GOALD=1 C10LP_ENTRY74=1 NEXTPNR_DIR=$NP; unset C10LP_RIM_RULE C10LP_ENTRY56 C10LP_ENTRY106 C10LP_FUZZ_ALLSLOTS
prefer() {   # $1 = out file: the entry's 29,461 hops minus the routed switches of this run's results so far
  python3 - "$1" $D/res_*.json <<'EOF'
import json, sys, os
hops = set(json.load(open("out/entry74_keys.json"))["heldout"])
seen = set()
for f in sys.argv[2:]:
    if os.path.exists(f):
        for e in json.load(open(f)).values(): seen |= set(e.get("routed switches") or [])
p = sorted(hops - seen); json.dump(p, open(sys.argv[1], "w"))
print(len(hops), "entry hops,", len(hops & seen), "seen in routes so far,", len(p), "preferred")
EOF
}
dbs() {   # $1 = tag: sdecode build, entrybase, walk cross-check, strict db, fingerprint check, chipdb, examples
  JOBS=8 python3 flow/sdecode.py build > $L/sdecode_$1.log 2>&1 || { log "STOP: sdecode build failed ($1)"; fin 1; }
  log "sdecode ($1): $(tail -1 $L/sdecode_$1.log | cut -c1-110)"
  python3 mapping/entrybase.py entry74 > $L/entrybase_$1.log 2>&1 || { log "STOP: entrybase ($1): $(tail -1 $L/entrybase_$1.log)"; fin 1; }
  log "entrybase ($1): $(tail -1 $L/entrybase_$1.log)"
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
  log "examples_check ($1) rc=$erc: $(grep -E 'examples \(goald\)' $L/examples_$1.log | tail -1) (a note, not a stop: the entry moves routes)"
}
bad() { python3 - $D/res_*.json <<'EOF'
import json, sys, os
out = []
for f in sys.argv[1:]:
    if not os.path.exists(f): continue
    try: d = json.load(open(f))
    except Exception: continue
    for k, e in d.items():
        if not e.get("certified"): continue
        hon = (e.get("xcheck") or {}).get("honoured")
        allhon = bool(hon) and hon[0] == hon[1]
        if e.get("equivalent") is False or (e.get("identical") is False and not e.get("unverified") and allhon): out.append(k)
print(" ".join(out))
EOF
}
report() {   # $1 tag: certified / identical, distinct entry switches in the routes per kind and row group, opened-14 uses
  python3 - $1 $D/res_*.json <<'EOF' >> $L/driver.log 2>&1
import json, sys, os, re, collections
tag = sys.argv[1]; hops = set(json.load(open("out/entry74_keys.json"))["heldout"])
import importlib; sys.path[:0] = ["mapping", "lib"]; import entrybase
opened = entrybase.check("entry74") - hops
n = collections.Counter(); used = set(); op = collections.defaultdict(list)
for f in sys.argv[2:]:
    if not os.path.exists(f): continue
    for k, e in json.load(open(f)).items():
        n["designs"] += 1; n["certified"] += bool(e.get("certified")); n["identical"] += e.get("identical") is True
        rs = set(e.get("routed switches") or []); used |= rs & hops
        for h in rs & opened: op[h].append(k)
def grp(h):
    y = int(re.search(r"C4_X\d+_Y(\d+)", h).group(1)) if re.search(r"C4_X\d+_Y(\d+)", h) else -1
    return "row 0" if y == 0 else "row 1" if y == 1 else "rows 15/20" if y in (15, 20) else "rows 26-28" if y in (26, 27, 28) else f"other ({y})"
kinds = collections.Counter((re.sub(r"_X\d+_Y\d+_N\d+_I\d+", "", h), grp(h)) for h in used)
print(f"{__import__('time').strftime('%F %T')} report {tag}: all results so far {dict(n)}; distinct entry switches used {len(used)}: " + "; ".join(f"{a} {b}: {c}" for (a, b), c in sorted(kinds.items())))
print(f"{__import__('time').strftime('%F %T')} report {tag}: opened-14 switches used: " + (json.dumps({h: v[:5] + ([f'+{len(v) - 5}'] if len(v) > 5 else []) for h, v in op.items()}) if op else "none"))
EOF
}
PIDS=""
stopall() { for p in $PIDS; do kill -TERM -$p 2>/dev/null; done; sleep 5
  for g in $(ps -eo pgid,ppid,args | awk '$2==1 && $0 ~ /make design/ && $0 ~ /c10lp-ev2/{print $1}' | sort -u); do kill -TERM -$g; done; }
batch() {   # $1 tag, $2 timeout s, then streams "label gridY n seed jobs" ...
  local tag=$1 to=$2; shift 2; PIDS=""; local labels="" desc="$*"
  for s in "$@"; do set -- $s
    setsid bash -c "exec env SV_GRID=8,4 SV_GRID_Y=$2 SV_SPREAD=1 C10LP_STRICTPLACE=1 SV_MAXREG=60 SV_RES=$D/res_${tag}_$1.json timeout $to python3 -u mapping/strictval.py $3 $4 --jobs $5 --regions 3" > $L/${tag}_$1.log 2>&1 &
    PIDS="$PIDS $!"; labels="$labels $1"
  done
  log "batch $tag: streams [$desc] (label gridY n seed jobs), timeout $to s; PGIDs$PIDS"
  local t0=$(date +%s) mmin=99
  while true; do
    alive=0; for p in $PIDS; do kill -0 $p 2>/dev/null && alive=1; done; [ $alive = 0 ] && break
    sleep 30; m=$(memav); [ $m -lt $mmin ] && mmin=$m
    B=$(bad); if [ -n "$B" ] || grep -qE 'equivalent False' $L/${tag}_*.log; then
      log "CERTIFIED BUT NOT IDENTICAL (all branches honoured) / NOT EQUIVALENT: stopping ($B)"; touch $D/FALSE; stopall; fin 2; fi
    [ $m -lt 10 ] && { log "MemAvailable $m GB < 10: stopping"; stopall; }
    [ -f $W/HOLD ] && { log "HOLD appeared: stopping"; stopall; fin 1; }
    [ -f $D/STOP ] && { log "STOP file: stopping"; stopall; rm -f $D/STOP; fin 1; }
  done
  sleep 5; for g in $(ps -eo pgid,ppid,args | awk '$2==1 && $0 ~ /make design/ && $0 ~ /c10lp-ev2/{print $1}' | sort -u); do kill -TERM -$g; done
  ELAPSED=$(( $(date +%s) - t0 ))
  log "batch $tag done in $ELAPSED s, MemAvailable min $mmin GB"
  for l in $labels; do log "batch $tag $l: $(grep 'fresh designs' $L/${tag}_$l.log | tail -1)"; done
  report $tag
}
# setup
log "ev2 start at $(git rev-parse --short HEAD); NEXTPNR_DIR=$NP"
export C10LP_PREFER=$D/prefer1.json; log "prefer 1: $(prefer $C10LP_PREFER)"
dbs 1
# rd270156 with its old settings (rows 0-5 grid, seed 270156): identical to Quartus's or not certified
batch rd 3600 "rd 1,2 1 270156 1"
python3 -c "
import json; e=json.load(open('$D/res_rd_rd.json'))['rd270156']; print('certified', e.get('certified'), 'identical', e.get('identical'), 'xcheck', e.get('xcheck'))" > $L/rd.txt 2>&1
log "rd270156: $(cat $L/rd.txt)"
grep -q "certified True identical True\|certified False" $L/rd.txt || { log "STOP: rd270156 neither identical nor uncertified"; fin 2; }
# timing round: 10 + 10
batch t 7200 "low 1,2 10 280000 10" "mid 13,20 10 280010 10"
T=$ELAPSED; TO=$(( T * 25 * 2 )); [ $TO -lt 3600 ] && TO=3600
log "timing: 10+10 designs in $T s -> expected about $(( T * 25 )) s per batch of 250+250; timeout $TO s"
batch b1 $TO "low 1,2 250 280020 10" "mid 13,20 250 280270 10"
export C10LP_PREFER=$D/prefer2.json; log "prefer 2: $(prefer $C10LP_PREFER)"
dbs 2
batch b2 $TO "low 1,2 250 280520 10" "mid 13,20 250 280770 10"
batch b3 $TO "top 25,25 150 281020 20"
log "all batches done"
fin 0
