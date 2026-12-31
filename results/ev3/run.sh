#!/bin/bash
# ev3 = Tycho 31 Dec: validation aimed at the edge entry's least used groups (C4->LI row 20, LE_BUFFER->C4 row 1,
# R4->C4 rows 20 / 28). Same build as ev2: 04ac351, C10LP_GOALD=1 C10LP_ENTRY74=1, ENTRY106 unset; worktree c10lp-ev3
# (fresh, inputs per copy.txt), own nextpnr copy nextpnr-ev3. Prefer = the 4,726 switches of those groups not used in ev2.
# Streams (boxes chosen so the groups' LABs lie inside them; ev2's grid never covered rows 21-23 or row 5):
#   r21: SV_GRID=8,4 SV_GRID_Y=21,21 SV_GRID_X=9,24 (boxes rows 21-24, X9-24: the only ones with output-pin starts)
#   r1:  SV_GRID=8,5 SV_GRID_Y=1,1 SV_GRID_X=1,16 (boxes rows 1-5, X1-16)
#   top: SV_GRID=8,4 SV_GRID_Y=25,25 (as ev2 b3)
# Pilot 20 per stream; then 200 per stream, except: LE_BUFFER->C4 row 1 unused in the pilot -> stream r1 stops and r21
# gets its 200 as well (Tycho). Seeds from 300000. Stop rule as ev2: certified and not identical with all branches
# honoured, or equivalent False -> stop everything. Designs using one of the 5 held switches are reported separately.
set -u
W=/home/kalle/claude-c10lp-workdir; C=$W/c10lp-ev3; D=$W/ev3-run; L=$D/logs; NP=$W/nextpnr-ev3; COMMIT=04ac351
log() { echo "$(date '+%F %T') $*" >> $L/driver.log; }
memav() { awk '/MemAvailable/{print int($2/1048576)}' /proc/meminfo; }
fin() { log "driver finished"; touch $D/all.done; exit ${1:-0}; }
mkdir -p $L
[ -f $W/HOLD ] && { log "HOLD exists: STOP"; fin 1; }
cd $C || fin 1
[ "$(git rev-parse --short HEAD)" = $COMMIT ] || { log "STOP: not at $COMMIT"; fin 1; }
export C10LP_GOALD=1 C10LP_ENTRY74=1 NEXTPNR_DIR=$NP C10LP_PREFER=$D/prefer.json
unset C10LP_RIM_RULE C10LP_ENTRY56 C10LP_ENTRY106 C10LP_FUZZ_ALLSLOTS
dbs() {
  JOBS=8 python3 flow/sdecode.py build > $L/sdecode.log 2>&1 || { log "STOP: sdecode build failed"; fin 1; }
  log "sdecode: $(tail -1 $L/sdecode.log | cut -c1-110)"
  python3 mapping/entrybase.py entry74 > $L/entrybase.log 2>&1 || { log "STOP: entrybase: $(tail -1 $L/entrybase.log)"; fin 1; }
  log "entrybase: $(tail -1 $L/entrybase.log)"
  python3 flow/walk_crosscheck.py > $L/walk.log 2>&1 || { log "STOP: walk_crosscheck failed: $(tail -1 $L/walk.log | cut -c1-120)"; fin 1; }
  log "walk_crosscheck: $(tail -1 $L/walk.log | cut -c1-120)"
  make strict-db NEXTPNR_DIR=$NP > $L/strictdb.log 2>&1 || { log "STOP: strict-db failed"; fin 1; }
  FP=$(C10LP_STRICT=1 python3 -c "import sys;sys.path[:0]=['lib'];import tablefp as T;print(T.fingerprint())")
  FPF=$(python3 -c "import json;print(json.load(open('out/chipdb-strict.bba.fp'))['tables'])")
  log "strict-db: chipdb $(sha256sum $NP/build-strict/share/himbaechel/c10lp/chipdb-10CL016.bin | cut -c1-16), tables $FP, .fp $FPF"
  [ "$FP" = "$FPF" ] || { log "STOP: fingerprint mismatch"; fin 1; }
  make chipdb NEXTPNR_DIR=$NP > $L/chipdb.log 2>&1 || { log "STOP: make chipdb failed"; fin 1; }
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
report() {   # $1 tag: per group distinct switches used before (ev2) / after, and uses, in certified identical designs
  python3 - $1 $D/res_*.json <<'EOF' >> $L/driver.log 2>&1
import json, sys, os, re, collections, time
W = "/home/kalle/claude-c10lp-workdir"
tag = sys.argv[1]; hops = set(json.load(open("out/entry74_keys.json"))["heldout"])
before = hops - set(json.load(open(W + "/ev2-run/unused.json")))
HELD = {"C4_X6_Y0_N0_I34->LOCAL_INTERCONNECT_X6_Y0_N0_I7", "C4_X6_Y0_N0_I34->LOCAL_INTERCONNECT_X6_Y0_N0_I8",
        "LE_BUFFER_X11_Y12_N0_I30->R4_X7_Y12_N0_I28", "LE_BUFFER_X11_Y4_N0_I30->R4_X7_Y4_N0_I28", "LE_BUFFER_X11_Y8_N0_I30->R4_X7_Y8_N0_I28"}
def grp(h):
    t = re.sub(r"_X\d+_Y\d+_N\d+_I\d+", "", h).replace("LOCAL_INTERCONNECT", "LI")
    m = re.search(r"C4_X\d+_Y(\d+)", h); return f"{t} row {int(m.group(1)) if m else -1}"
G = ["C4->LI row 20", "LE_BUFFER->C4 row 1", "R4->C4 row 20", "R4->C4 row 28"]
n = collections.Counter(); used = set(); uses = collections.Counter(); held = collections.defaultdict(list); per = {}
for f in sys.argv[2:]:
    if not os.path.exists(f): continue
    s = os.path.basename(f)[4:-5]; c = collections.Counter()
    for k, e in json.load(open(f)).items():
        n["designs"] += 1; n["certified"] += bool(e.get("certified")); n["identical"] += e.get("identical") is True
        rs = set(e.get("routed switches") or [])
        for h in rs & HELD: held[h].append(k)
        if e.get("certified") and e.get("identical") is True:
            c["ok"] += 1
            for h in rs & hops:
                used.add(h); g = grp(h)
                if g in G: uses[g] += 1; c[g] += 1
    per[s] = dict(c)
tot = collections.Counter(grp(h) for h in hops)
ts = time.strftime('%F %T')
print(f"{ts} report {tag}: {dict(n)}; per stream (certified identical designs, uses per group): {json.dumps(per)}")
for g in G:
    b = {h for h in before if grp(h) == g}; a = b | {h for h in used if grp(h) == g}
    print(f"{ts} report {tag}: {g}: {tot[g]} switches; distinct used before (ev2) {len(b)}, after {len(a)} (+{len(a) - len(b)}); uses in ev3 {uses[g]}")
print(f"{ts} report {tag}: held switches used: " + (json.dumps(dict(held)) if held else "none"))
EOF
}
PIDS=""
stopall() { for p in $PIDS; do kill -TERM -$p 2>/dev/null; done; sleep 5
  for g in $(ps -eo pgid,ppid,args | awk '$2==1 && $0 ~ /make design/ && $0 ~ /c10lp-ev3/{print $1}' | sort -u); do kill -TERM -$g; done; }
batch() {   # $1 tag, $2 timeout s, then streams "label grid gridY gridX n seed jobs" (gridX "-" = none)
  local tag=$1 to=$2; shift 2; PIDS=""; local labels="" desc="$*"
  for s in "$@"; do set -- $s
    local gx=""; [ "$4" != "-" ] && gx="SV_GRID_X=$4"
    setsid bash -c "exec env SV_GRID=$2 SV_GRID_Y=$3 $gx SV_SPREAD=1 C10LP_STRICTPLACE=1 SV_MAXREG=60 SV_RES=$D/res_${tag}_$1.json timeout $to python3 -u mapping/strictval.py $5 $6 --jobs $7 --regions 3" > $L/${tag}_$1.log 2>&1 &
    PIDS="$PIDS $!"; labels="$labels $1"
  done
  log "batch $tag: streams [$desc] (label grid gridY gridX n seed jobs), timeout $to s; PGIDs$PIDS"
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
  sleep 5; for g in $(ps -eo pgid,ppid,args | awk '$2==1 && $0 ~ /make design/ && $0 ~ /c10lp-ev3/{print $1}' | sort -u); do kill -TERM -$g; done
  ELAPSED=$(( $(date +%s) - t0 ))
  log "batch $tag done in $ELAPSED s, MemAvailable min $mmin GB"
  for l in $labels; do log "batch $tag $l: $(grep 'fresh designs' $L/${tag}_$l.log | tail -1)"; done
  report $tag
}
log "ev3 start at $(git rev-parse --short HEAD); NEXTPNR_DIR=$NP; prefer $(python3 -c "import json;print(len(json.load(open('$D/prefer.json'))))") switches"
dbs
batch p 3600 "r21 8,4 21,21 9,24 20 300000 7" "r1 8,5 1,1 1,16 20 300020 7" "top 8,4 25,25 - 20 300040 7"
R1=$(python3 -c "
import json, re
d = json.load(open('$D/res_p_r1.json')); n = 0
for e in d.values():
    if e.get('certified') and e.get('identical') is True:
        n += sum(1 for h in (e.get('routed switches') or []) if re.match(r'LE_BUFFER_X\d+_Y\d+_N0_I\d+->C4_X\d+_Y1_', h))
print(n)")
log "pilot: LE_BUFFER->C4 row 1 uses in stream r1: $R1"
if [ "$R1" = 0 ]; then
  log "LE_BUFFER->C4 row 1 unused in the pilot: stream r1 stops, r21 gets its 200 designs too (Tycho)"
  batch m 14400 "r21 8,4 21,21 9,24 400 300100 14" "top 8,4 25,25 - 200 300500 7"
else
  batch m 14400 "r21 8,4 21,21 9,24 200 300100 7" "r1 8,5 1,1 1,16 200 300300 7" "top 8,4 25,25 - 200 300500 7"
fi
log "all batches done"
fin 0
