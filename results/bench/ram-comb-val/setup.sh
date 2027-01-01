#!/bin/bash
# #106 RAM inputs from LUTs/adders/pins (Tycho 1 Jan 07:40): fresh worktree c10lp-rc106 at research/106-ram e9893b6; new private
# nextpnr-rc106: the nextpnr-f1 source (c54af70 + route-caps.patch) without its build dirs, + placer-region.patch (NOT in
# nextpnr-f1), uarch = a real copy of the worktree's nextpnr/uarch; fresh cmake build. Then the RAM tables as for the narrow run
# (entry load without RAM106), strict-db, sdecode build, fingerprint check; C10LP_GOALD=1 C10LP_RAM106=1.
set -u
W=/home/kalle/claude-c10lp-workdir; C=$W/c10lp-rc106; L=$W/rc106-run/logs; N=$W/nextpnr-rc106
log() { echo "$(date '+%F %T') $*" >> $L/setup.log; }
[ -e $C ] || git -C $W/c10lp worktree add -q --detach $C e9893b6 || { log "worktree add failed"; exit 1; }
cd $C; n=0; while read f; do [ -e $f ] && continue; [ -e $W/c10lp/$f ] || continue; mkdir -p $(dirname $f); cp -p $W/c10lp/$f $f && n=$((n+1)); done < $W/fill-run/copy.txt
log "worktree at $(git rev-parse --short HEAD), $n inputs"
if [ ! -e $N/build/nextpnr-himbaechel ]; then
  rsync -a --exclude=/build --exclude=/build-strict $W/nextpnr-f1/ $N/ || { log "nextpnr source copy failed"; exit 1; }
  rm -rf $N/himbaechel/uarch/c10lp && cp -rp $C/nextpnr/uarch $N/himbaechel/uarch/c10lp || { log "uarch copy failed"; exit 1; }
  ( cd $N && git apply --reverse --check $C/nextpnr/route-caps.patch ) || { log "route-caps.patch not as in the worktree"; exit 1; }
  ( cd $N && patch -p1 < $C/nextpnr/placer-region.patch ) > $L/patch.log 2>&1 || { log "placer-region.patch failed"; exit 1; }
  log "nextpnr-rc106 source: $(git -C $N log -1 --format=%h), route-caps present, placer-region applied, uarch from e9893b6"
  ( cd $N && cmake -S . -B build -DUSE_IPO=OFF -DARCH=himbaechel -DHIMBAECHEL_UARCH=c10lp -DCMAKE_BUILD_TYPE=Release -DBUILD_GUI=OFF -DBUILD_PYTHON=ON && cmake --build build --target bbasm nextpnr-himbaechel -j 28 ) > $L/build.log 2>&1 || { log "nextpnr build failed"; exit 1; }
  log "nextpnr built: $(sha256sum $N/build/nextpnr-himbaechel | cut -c1-16)"
fi
export NEXTPNR_DIR=$N C10LP_GOALD=1 C10LP_RAM106=1; unset C10LP_PREFER C10LP_RIM_RULE
D=$W/c10lp-results/results/bench/ram-in
C10LP_RAM106= python3 mapping/m9kramentry.py $D/x13_entry_candidates.json.gz $D/x25_entry_candidates.json.gz $D/x13_out_candidates.json.gz $D/x25_out_candidates.json.gz --switches $W/c10lp-bl5/out/strict_switches_goald.json > $L/entry.log 2>&1 || { log "m9kramentry failed"; exit 1; }
log "entry md5 $(md5sum out/entry106ram_codes.json out/m9kram_strict.json | cut -c1-8 | tr '\n' ' ')"
make strict-db NEXTPNR_DIR=$N > $L/strictdb.log 2>&1 || { log "strict-db failed"; exit 1; }
C10LP_STRICT=1 JOBS=8 python3 flow/sdecode.py build > $L/sdecode.log 2>&1 || { log "sdecode failed"; exit 1; }
log "sdecode: $(tail -1 $L/sdecode.log | cut -c1-120)"
FP=$(C10LP_STRICT=1 python3 -c "import sys;sys.path[:0]=['lib'];import tablefp as T;print(T.fingerprint())")
FPF=$(python3 -c "import json;print(json.load(open('out/chipdb-strict.bba.fp'))['tables'])")
log "tables $FP .fp $FPF chipdb $(sha256sum $N/build-strict/share/himbaechel/c10lp/chipdb-10CL016.bin | cut -c1-16)"
[ "$FP" = "$FPF" ] || { log "fingerprint mismatch"; exit 1; }
log "setup done"; touch $W/rc106-run/setup.done
