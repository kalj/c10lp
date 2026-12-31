#!/bin/bash
# ev4 = Tycho 31 Dec: edge-entry (#74) validation in the 580 LABs outside every ev1+ev2 box. research/74-edge3 0aa0f1a
# (13d06ce's five holds + master fb7da67's output-LE fix + SV_BOXES), C10LP_GOALD=1 C10LP_ENTRY74=1; worktree c10lp-ev4,
# nextpnr-ev4. Waits for ev3 (ev3-run/all.done + m2.done) and tables.sh (tables.ok = fingerprint without prefer equals
# Tycho's ccce3645dc284b3d). Prefer = entry switches unused in ev1-ev3 (certified identical designs) with an end in an
# ev4 box, held ones excluded. Explicit boxes (SV_BOXES), streams of 4-5 boxes (never 7, SV_SPREAD's seed*7 start):
#   A rows 5-8 X1-40, B rows 9-12 X1-40, C X25-40 rows 13-20 + 33,25,40,28, D rows 20-24 X1-8 / X25-40 (+ 9,21 / 17,21
#   only if ev3 left a LAB of them uncovered). Pilot 20 per stream (seeds 310000+), then 200 per stream for each stream
#   whose pilot used an entry switch new for ev1-ev3; 0 false certificates required. Stop rule as ev2/ev3.
set -u
W=/home/kalle/claude-c10lp-workdir; C=$W/c10lp-ev4; D=$W/ev4-run; L=$D/logs; NP=$W/nextpnr-ev4; COMMIT=0aa0f1a
log() { echo "$(date '+%F %T') $*" >> $L/driver.log; }
memav() { awk '/MemAvailable/{print int($2/1048576)}' /proc/meminfo; }
fin() { log "driver finished"; touch $D/all.done; exit ${1:-0}; }
log "ev4 run2 (after the stale decoder cache): waiting for ev3 and the tables"
until [ -f $W/ev3-run/all.done ] && [ -f $W/ev3-run/m2.done ] && { [ -f $D/tables.ok ] || grep -q 'tables.sh finished' $L/driver.log; }; do sleep 60; done
[ -f $D/tables.ok ] || { log "STOP: tables not OK"; fin 1; }
[ -f $W/ev3-run/FALSE ] && { log "STOP: ev3 had a false certificate"; fin 1; }
[ -f $W/HOLD ] && { log "HOLD exists: STOP"; fin 1; }
cd $C || fin 1
[ "$(git rev-parse --short HEAD)" = $COMMIT ] || { log "STOP: not at $COMMIT"; fin 1; }
export C10LP_GOALD=1 C10LP_ENTRY74=1 NEXTPNR_DIR=$NP
unset C10LP_RIM_RULE C10LP_ENTRY56 C10LP_ENTRY106 C10LP_FUZZ_ALLSLOTS
# streams and prefer list (stream D keeps 9,21 / 17,21 only if ev3's certified designs left one of their LABs out)
python3 - > $L/plan.log 2>&1 <<'EOF' || { log "STOP: plan failed: $(tail -1 $L/plan.log)"; fin 1; }
import json, sys, glob, re
sys.path[:0] = ["lib", "flow", "mapping"]
import basegen as B
W = "/home/kalle/claude-c10lp-workdir"
labs = {(x, y) for (x, y), _f, _l in B.labs()}
def box(b): x0, y0, x1, y1 = map(int, b.split(",")); return {(x, y) for x in range(x0, x1 + 1) for y in range(y0, y1 + 1)} & labs
entry = set(json.load(open("out/entry74_keys.json"))["heldout"]); held = {"C4_X6_Y0_N0_I34->LOCAL_INTERCONNECT_X6_Y0_N0_I7", "C4_X6_Y0_N0_I34->LOCAL_INTERCONNECT_X6_Y0_N0_I8", "LE_BUFFER_X11_Y12_N0_I30->R4_X7_Y12_N0_I28", "LE_BUFFER_X11_Y4_N0_I30->R4_X7_Y4_N0_I28", "LE_BUFFER_X11_Y8_N0_I30->R4_X7_Y8_N0_I28"}
used = set(); ev3cov = set()
for f in glob.glob(W + "/ev1-run/res_*.json") + glob.glob(W + "/ev2-run/res_*.json") + glob.glob(W + "/ev3-run/res_*.json"):
    for e in json.load(open(f)).values():
        if e.get("certified") and e.get("identical") is True:
            used |= set(e.get("routed switches") or []) & entry
            if "/ev3-run/" in f and e.get("region"): ev3cov |= box(e["region"])
S = {"A": [f"{x},5,{x+7},8" for x in (1, 9, 17, 25, 33)], "B": [f"{x},9,{x+7},12" for x in (1, 9, 17, 25, 33)],
     "C": ["25,13,32,16", "33,13,40,16", "25,17,32,20", "33,17,40,20", "33,25,40,28"],
     "D": ["1,20,8,23", "1,21,8,24", "25,21,32,24", "33,21,40,24"]}
for b in ("9,21,16,24", "17,21,24,24"):
    left = box(b) - ev3cov
    print(f"stream D: {b}: {len(left)} LABs not covered by ev3's certified designs" + (" -> kept" if left else " -> left out"))
    if left: S["D"].append(b)
for k, v in S.items(): assert len(v) != 7 and all(box(b) for b in v), k
def xy(n): m = re.match(r"\w+?_X(\d+)_Y(\d+)_", n); return (int(m[1]), int(m[2])) if m else None
allL = set().union(*(box(b) for v in S.values() for b in v))
pref = sorted(h for h in entry - used - held if any(xy(n) in allL for n in h.split("->")))
json.dump(pref, open(W + "/ev4-run/prefer.json", "w")); json.dump(S, open(W + "/ev4-run/streams.json", "w"))
json.dump(sorted(used), open(W + "/ev4-run/used_ev1_3.json", "w"))
print(f"entry {len(entry)}, held {len(held)}, used in ev1-ev3 {len(used)}, ev4 LABs {len(allL)}, prefer {len(pref)}")
print("streams " + "; ".join(f"{k}={';'.join(v)}" for k, v in S.items()))
EOF
while read l; do log "plan: $l"; done < $L/plan.log
export C10LP_PREFER=$D/prefer.json
# run2 (08:05): pilot 1 was refused in full ("decode incomplete"): tables.sh built the decoder cache without the prefer
# list, and the decoder refuses a cache stamped with other settings. Rebuild it with the prefer list set (as ev3 did), and
# check on one of pilot 1's refused files (it decodes completely with the right cache) before any design.
JOBS=8 python3 flow/sdecode.py build > $L/sdecode2.log 2>&1 || { log "STOP: sdecode build (with prefer) failed"; fin 1; }
log "sdecode with prefer: $(tail -1 $L/sdecode2.log | cut -c1-110)"
python3 flow/sdecode.py $D/pilot1_stale/sv/res_p_A/ypnr_rd310000.rbf.refused > $L/decodecheck.log 2>&1 || { log "STOP: decode check failed: $(tail -1 $L/decodecheck.log | cut -c1-200)"; fin 1; }
log "decode check (pilot 1 rd310000 with the new cache): $(tail -1 $L/decodecheck.log | cut -c1-200)"
make strict-db NEXTPNR_DIR=$NP > $L/strictdb.log 2>&1 || { log "STOP: strict-db failed"; fin 1; }
FP=$(C10LP_STRICT=1 python3 -c "import sys;sys.path[:0]=['lib'];import tablefp as T;print(T.fingerprint())")
FPF=$(python3 -c "import json;print(json.load(open('out/chipdb-strict.bba.fp'))['tables'])")
log "strict-db with prefer: chipdb $(sha256sum $NP/build-strict/share/himbaechel/c10lp/chipdb-10CL016.bin | cut -c1-16), tables $FP, .fp $FPF"
[ "$FP" = "$FPF" ] || { log "STOP: fingerprint mismatch"; fin 1; }
make chipdb NEXTPNR_DIR=$NP > $L/chipdb.log 2>&1 || { log "STOP: make chipdb failed"; fin 1; }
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
report() {   # $1 tag: LABs newly covered, distinct entry switches before/after per group, counts, held uses, #109 refusals
  python3 - $1 $D/res_*.json <<'EOF' >> $L/driver.log 2>&1
import json, sys, os, re, collections, time
sys.path[:0] = ["lib", "flow", "mapping"]
import basegen as B
W = "/home/kalle/claude-c10lp-workdir"; D = W + "/ev4-run"
labs = {(x, y) for (x, y), _f, _l in B.labs()}
def box(b): x0, y0, x1, y1 = map(int, b.split(",")); return {(x, y) for x in range(x0, x1 + 1) for y in range(y0, y1 + 1)} & labs
tag = sys.argv[1]; entry = set(json.load(open("out/entry74_keys.json"))["heldout"]); held = {"C4_X6_Y0_N0_I34->LOCAL_INTERCONNECT_X6_Y0_N0_I7", "C4_X6_Y0_N0_I34->LOCAL_INTERCONNECT_X6_Y0_N0_I8", "LE_BUFFER_X11_Y12_N0_I30->R4_X7_Y12_N0_I28", "LE_BUFFER_X11_Y4_N0_I30->R4_X7_Y4_N0_I28", "LE_BUFFER_X11_Y8_N0_I30->R4_X7_Y8_N0_I28"}
before = set(json.load(open(D + "/used_ev1_3.json")))
def grp(h):
    t = re.sub(r"_X\d+_Y\d+_N\d+_I\d+", "", h).replace("LOCAL_INTERCONNECT", "LI")
    m = re.search(r"C4_X\d+_Y(\d+)", h); return f"{t} row {int(m.group(1)) if m else -1}"
n = collections.Counter(); used = set(); hu = collections.defaultdict(list); cov = set(); per = {}; r109 = []
for f in sys.argv[2:]:
    if not os.path.exists(f): continue
    s = os.path.basename(f)[4:-5]; c = collections.Counter(); new = set()
    for k, e in json.load(open(f)).items():
        n["designs"] += 1; n["certified"] += bool(e.get("certified")); n["identical"] += e.get("identical") is True
        rs = set(e.get("routed switches") or [])
        for h in rs & held: hu[h].append(k)
        if "required cell not as written" in json.dumps(e.get("causes") or e.get("refused_after_certificate") or ""): r109.append(k)
        if e.get("certified") and e.get("identical") is True:
            c["ok"] += 1; u = (rs & entry) - held; used |= u; new |= u - before
            if e.get("region"): cov |= box(e["region"])
    c["new entry switches"] = len(new); per[s] = dict(c)
ts = time.strftime('%F %T'); B_ = before - held
print(f"{ts} report {tag}: {dict(n)}; per stream: {json.dumps(per)}")
print(f"{ts} report {tag}: LABs newly covered (inside a box with a certified identical ev4 design): {len(cov)}")
print(f"{ts} report {tag}: entry switches used, ev1-ev3 {len(B_)} -> after {len(B_ | used)} (+{len(used - B_)}), held excluded")
gb = collections.Counter(map(grp, B_)); ga = collections.Counter(map(grp, B_ | used)); tot = collections.Counter(map(grp, entry))
ch = sorted(((g, gb[g], ga[g], tot[g]) for g in ga if ga[g] != gb[g]), key=lambda t: t[1] - t[2])
print(f"{ts} report {tag}: per group (before -> after of total), changed groups: " + "; ".join(f"{g} {b}->{a}/{t}" for g, b, a, t in ch))
print(f"{ts} report {tag}: held switches used (not counted): " + (json.dumps(dict(hu)) if hu else "none"))
print(f"{ts} report {tag}: refused 'required cell not as written' (#109, separate): {len(r109)} {' '.join(r109[:20])}")
json.dump({"per_stream": per, "new": sorted(used - B_), "groups": {g: [gb[g], ga[g], tot[g]] for g in tot}, "covered": sorted(cov)}, open(f"{D}/report_{tag}.json", "w"))
EOF
}
PIDS=""
stopall() { for p in $PIDS; do kill -TERM -$p 2>/dev/null; done; sleep 5
  for g in $(ps -eo pgid,ppid,args | awk '$2==1 && $0 ~ /make design/ && $0 ~ /c10lp-ev4/{print $1}' | sort -u); do kill -TERM -$g; done; }
batch() {   # $1 tag, $2 timeout s, then "stream n seed jobs"
  local tag=$1 to=$2; shift 2; PIDS=""; local labels="" desc="$*"
  for s in "$@"; do set -- $s
    local bx=$(python3 -c "import json;print(';'.join(json.load(open('$D/streams.json'))['$1']))")
    setsid bash -c "exec env SV_BOXES='$bx' SV_SPREAD=1 C10LP_STRICTPLACE=1 SV_MAXREG=60 SV_RES=$D/res_${tag}_$1.json timeout $to python3 -u mapping/strictval.py $2 $3 --jobs $4 --regions 3" > $L/${tag}_$1.log 2>&1 &
    PIDS="$PIDS $!"; labels="$labels $1"
  done
  log "batch $tag: streams [$desc] (stream n seed jobs), timeout $to s; PGIDs$PIDS"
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
  sleep 5; for g in $(ps -eo pgid,ppid,args | awk '$2==1 && $0 ~ /make design/ && $0 ~ /c10lp-ev4/{print $1}' | sort -u); do kill -TERM -$g; done
  log "batch $tag done in $(( $(date +%s) - t0 )) s, MemAvailable min $mmin GB"
  for l in $labels; do log "batch $tag $l: $(grep 'fresh designs' $L/${tag}_$l.log | tail -1)"; done
  report $tag
}
batch p 3600 "A 20 310000 7" "B 20 310020 7" "C 20 310040 7" "D 20 310060 7"
GO=$(python3 -c "
import json; p = json.load(open('$D/report_p.json'))['per_stream']
print(' '.join(s[2:] for s, c in sorted(p.items()) if c.get('new entry switches', 0) > 0))")
log "pilot: streams with entry switches new for ev1-ev3: [$GO]; the others stop (Tycho)"
[ -z "$GO" ] && { log "no stream goes on"; fin 0; }
ARGS=(); k=0; for s in $GO; do ARGS+=("$s 200 $((310100 + 200 * k)) 7"); k=$((k + 1)); done
batch m 18000 "${ARGS[@]}"
log "all batches done"
fin 0
