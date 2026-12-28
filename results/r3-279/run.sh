#!/bin/bash
# r3-279 (coordinator message 2026-12-28 ~08:20, containment): Quartus probes of r3-278's 298 undecided, certified, not
# validated switches, results/r3-279/cells298.json (179b92f). Worktree ../c10lp-r3-279 at bccb184 (sdecode 581,284).
# tiersample --cells --keys 298 --builds 6 --pack 5 --seed 9405, 12 workers (zen: ~11 GB + ~2 GB/worker), 4 h stop (2x).
# Memory guard: MemAvailable < 8 GB stops the run; verdicts then come from --from-partial. Push to results/r3-279/.
set -u
W=/home/kalle/claude-c10lp-workdir; D=$W/r3-279-run; L=$D/logs; C=$W/c10lp-r3-279
Q=$W/c10lp-results; R=$Q/results/r3-279
log() { echo "$(date '+%F %T') $*" >> $L/driver.log; }
memav() { awk '/MemAvailable/{print int($2/1048576)}' /proc/meminfo; }
push() {
  ( flock 9
    ( cd $Q && git pull -q --rebase origin results && mkdir -p $R && cp -p $D/r3279_probe.json.gz $D/summary279.txt $D/run.sh $R/ 2>/dev/null
      cp -p $L/probe.log $R/probe.log 2>/dev/null; cp -p $L/time.txt $R/time.txt 2>/dev/null
      git add results/r3-279 && { git diff --cached --quiet || git commit -qm "$1

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_01EsqNNyfVZs1Y2vLbEkpobG"; }
      for i in 1 2 3; do git pull -q --rebase origin results && git push -q origin HEAD:results && exit 0; sleep 10; done; exit 1 ) >> $L/push.log 2>&1
  ) 9> $W/r3-252-run/logs/push.lock && log "pushed: $1" || log "push failed: $1"
}
cd $C || exit 1
[ "$(git rev-parse --short HEAD)" = bccb184 ] || { log "worktree not at bccb184: stopping"; log "driver finished"; exit 1; }
ARGS="--cells $D/cells298.json --keys 298 --builds 6 --pack 5 --workers 12 --seed 9405 --out out/r3279_probe.json"
export C10LP_GOALD=1 C10LP_FUZZ=$C/out/r3279_builds
mkdir -p $C10LP_FUZZ
setsid bash -c "exec timeout 14400 /usr/bin/time -v -o $L/time.txt python3 -u mapping/tiersample.py $ARGS" > $L/probe.log 2>&1 &
P=$!; t0=$(date +%s); lo=999; why=""; last=$t0
log "start: pid/PGID $P, $ARGS, C10LP_FUZZ=$C10LP_FUZZ, MemAvailable $(memav) GB"
while kill -0 $P 2>/dev/null; do
  m=$(memav); [ $m -lt $lo ] && lo=$m
  if [ -z "$why" ] && [ $m -lt 8 ]; then why="guard: MemAvailable $m GB < 8"; log "$why, stopping PGID $P"; kill -TERM -$P; fi
  if [ -z "$why" ] && [ -f $W/HOLD ] && [ $(df -BG --output=avail /home | tail -1 | tr -dc 0-9) -lt 25 ]; then why="guard: /home < 25 GB"; log "$why, stopping PGID $P"; kill -TERM -$P; fi
  if [ $(( $(date +%s) - last )) -ge 1800 ]; then last=$(date +%s); log "progress: $(( (last-t0)/60 )) min, $(find $C10LP_FUZZ -name '*.rbf' | wc -l) builds, MemAvailable $m GB (lowest $lo)"; fi
  sleep 15
done
wait $P; rc=$?; dt=$(( ($(date +%s) - t0) / 60 ))
kind=full
if [ ! -s out/r3279_probe.json ] && [ -s out/r3279_probe.json.partial ]; then
  kind=partial; log "rc=$rc after $dt min ${why}: verdicts from the partial file"
  timeout 3600 python3 -u mapping/tiersample.py $ARGS --from-partial out/r3279_probe.json.partial >> $L/probe.log 2>&1; log "from-partial rc=$?"
fi
log "rc=$rc $kind $dt min, $(find $C10LP_FUZZ -name '*.rbf' | wc -l) builds, MemAvailable lowest $lo GB ${why}"
[ -s out/r3279_probe.json ] && gzip -9c out/r3279_probe.json > $D/r3279_probe.json.gz
python3 - out/r3279_probe.json "$rc" "$kind" "$dt" "$lo" <<'PY' > $D/summary279.txt 2>&1
import json, sys, collections
p, rc, kind, dt, lo = sys.argv[1:]
print(f"# r3-279: tiersample --cells of r3-278's 298 undecided, certified, not validated switches (cells298.json, 179b92f) at bccb184 (sdecode 581,284), goal D")
print(f"# --keys 298 --builds 6 --pack 5 --workers 12 --seed 9405; rc={rc} ({kind}), {dt} min, MemAvailable lowest {lo} GB")
d = json.load(open(p))
V = collections.Counter(e.get("verdict") for e in d.values()); F = collections.Counter(e.get("far verdict") for e in d.values())
print(f"keys {len(d)}\nverdicts {dict(V.most_common())}\nfar verdicts {dict(F.most_common())}")
print("cross (verdict | far verdict):")
for (v, f), n in collections.Counter((e.get("verdict"), e.get("far verdict")) for e in d.values()).most_common(): print(f"  {n:4d}  {v} | {f}")
print("not confirmed, or far verdict not clean (hop: verdict | far verdict | builds/honoured):")
for h, e in sorted(d.items()):
    if e.get("verdict") != "confirmed" or "refuted" in str(e.get("far verdict")) or "u's" in str(e.get("far verdict")):
        print(f"  {h}: {e.get('verdict')} | {e.get('far verdict')} | {e.get('builds')}/{e.get('honoured')}")
PY
grep -a -E 'sampled of|^far cells|upper' $L/probe.log | tail -4 >> $D/summary279.txt
push "r3-279: Done (rc=$rc, $kind, $dt min)"
log "driver finished"
