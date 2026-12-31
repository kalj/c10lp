#!/bin/bash
# #106 paired ROM run (Tycho 31 Dec): which nextpnr. old = nextpnr-rom (pinned, 554bed41943a6e9a) in worktree c10lp-rom
# (4dcba17); new = nextpnr-rom2 (+ nextpnr/placer-region.patch, 69bf46d56e9b8f38) in c10lp-rom2 (5fce0b2 = 4dcba17 + the
# patch file only). Same tables f48d2c3826fcea93, same chip databases (strict 79cd3ab4f5bcef8f). C10LP_GOALD=1
# C10LP_ENTRY106=1, no prefer, no RV_PARTIAL. Pilot: seeds 350100-350109 with both; main: 351000-351299 with both, started
# by this driver only if the pilot has 0 different files and the estimate is under 5 h (else it stops and I ask).
# Stop rule: any certified design with identical False (romval sets it only with every branch honoured) -> stop all.
# Memory: MemAvailable < 10 GB -> stop (no user systemd scopes in this session). A sampler logs every nextpnr process's
# executable and working directory (proof that each stream uses its own binary).
set -u
W=/home/kalle/claude-c10lp-workdir; D=$W/rompair-run; L=$D/logs
log() { echo "$(date '+%F %T') $*" >> $L/driver.log; }
fin() { kill $SPID 2>/dev/null; log "driver finished"; touch $D/all.done; exit ${1:-0}; }
memav() { awk '/MemAvailable/{print int($2/1048576)}' /proc/meminfo; }
( while true; do for p in $(ps -eo pid,comm | awk '$2=="nextpnr-himbaec"{print $1}'); do
    echo "$(date +%T) $p $(readlink /proc/$p/exe) $(readlink /proc/$p/cwd)"; done; sleep 20; done ) >> $L/binaries.log 2>/dev/null &
SPID=$!
PIDS=""
stopall() { for p in $PIDS; do kill -TERM -$p 2>/dev/null; done; }
stream() {   # $1 tag, $2 old|new, $3 n, $4 seed0, $5 jobs
  local wt=c10lp-rom np=nextpnr-rom; [ $2 = new ] && { wt=c10lp-rom2; np=nextpnr-rom2; }
  setsid bash -c "cd $W/$wt && exec env C10LP_GOALD=1 C10LP_ENTRY106=1 NEXTPNR_DIR=$W/$np RV_RES=$D/res_$1_$2.json \
    timeout 36000 python3 -u mapping/romval.py $3 $4 --jobs $5" > $L/$1_$2.log 2>&1 &
  PIDS="$PIDS $!"
}
bad() { python3 -c "
import json, sys, os
out = []
for f in sys.argv[1:]:
    if os.path.exists(f):
        try: d = json.load(open(f))
        except Exception: continue
        out += [k for k, r in d.items() if r.get('certified') and r.get('identical') is False]
print(' '.join(out))" $D/res_*.json; }
batch() {   # $1 tag $2 n $3 seed0 $4 jobs
  PIDS=""; stream $1 old $2 $3 $4; stream $1 new $2 $3 $4
  log "batch $1: $2 designs from $3 with both binaries, --jobs $4 each; PGIDs$PIDS"
  local t0=$(date +%s) mmin=99
  while true; do
    alive=0; for p in $PIDS; do kill -0 $p 2>/dev/null && alive=1; done; [ $alive = 0 ] && break
    sleep 30; m=$(memav); [ $m -lt $mmin ] && mmin=$m
    B=$(bad); [ -n "$B" ] && { log "CERTIFIED BUT DIFFERENT: $B: stopping everything"; touch $D/FALSE; stopall; fin 2; }
    [ $m -lt 10 ] && { log "MemAvailable $m GB < 10: stopping"; stopall; fin 1; }
    [ -f $W/HOLD ] && { log "HOLD: stopping"; stopall; fin 1; }
    [ -f $D/STOP ] && { log "STOP file: stopping"; stopall; rm -f $D/STOP; fin 1; }
  done
  WALL=$(( $(date +%s) - t0 ))
  log "batch $1 done in $WALL s, MemAvailable min $mmin GB"
  for s in old new; do log "batch $1 $s: $(tail -1 $L/$1_$s.log | cut -c1-250)"; done
}
[ -f $W/HOLD ] && { log "HOLD: STOP"; fin 1; }
log "rompair start: old $(sha256sum $W/nextpnr-rom/build-strict/nextpnr-himbaechel | cut -c1-16), new $(sha256sum $W/nextpnr-rom2/build-strict/nextpnr-himbaechel | cut -c1-16); chipdb $(sha256sum $W/nextpnr-rom/build-strict/share/himbaechel/c10lp/chipdb-10CL016.bin | cut -c1-16) / $(sha256sum $W/nextpnr-rom2/build-strict/share/himbaechel/c10lp/chipdb-10CL016.bin | cut -c1-16)"
batch p 10 350100 5
python3 - $D $WALL > $L/pilot_check.log 2>&1 <<'EOF'
import json, sys, collections
D, wall = sys.argv[1], int(sys.argv[2])
o = json.load(open(f"{D}/res_p_old.json")); n = json.load(open(f"{D}/res_p_new.json"))
diff = [k for d in (o, n) for k, r in d.items() if r.get("certified") and r.get("identical") is False]
seen = collections.defaultdict(set)
for ln in open(f"{D}/logs/binaries.log"):
    f = ln.split()
    if len(f) >= 4: seen[f[3].rsplit("/", 1)[-1]].add(f[2])
ok_bin = seen.get("c10lp-rom", set()) <= {"/home/kalle/claude-c10lp-workdir/nextpnr-rom/build-strict/nextpnr-himbaechel"} and \
         seen.get("c10lp-rom2", set()) <= {"/home/kalle/claude-c10lp-workdir/nextpnr-rom2/build-strict/nextpnr-himbaechel"} and len(seen) == 2
est = wall * 30 * 5 / 7          # 300 designs instead of 10, 7 jobs instead of 5 per stream
print(f"designs old {len(o)} new {len(n)}; different {diff}; binaries by worktree {dict((k, sorted(v)) for k, v in seen.items())}; own binary each: {ok_bin}; estimate {est / 3600:.1f} h")
print("GO" if not diff and ok_bin and len(o) == 10 and len(n) == 10 and est < 5 * 3600 else "ASK")
EOF
log "pilot check: $(head -1 $L/pilot_check.log | cut -c1-500)"
if [ "$(tail -1 $L/pilot_check.log)" != GO ]; then log "pilot: not going on (ask Tycho)"; touch $D/ASK; fin 0; fi
batch m 300 351000 7
log "all batches done"
fin 0
