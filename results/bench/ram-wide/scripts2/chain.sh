#!/bin/bash
# ram-wide part 2 chain (Tycho 1 Jan): the c5 pipeline with the 2,400 rampw 36x256 builds added (routes wA measure, wB held out), same rules.
# inputs: m9kcodes_in (routes sA sgA sfA tA + wA) -> raminhold_w6 -> rampool_w6 X13 + X25 -> x13/x25_entry_candidates_w6.json.gz
# outputs: ramout_codes (routes A gA fA + wA) -> m9kown -> ramout_check -> ramoutentry_w6 -> rampool_out_w6 X13 + X25 -> x13/x25_out_candidates_w6
# Stops on rw106-run/STOP, a failed build, or MemAvailable < 8 GB.
W=/home/kalle/claude-c10lp-workdir; R=$W/ram106-run; P=$W/rw106-run; O=$P/chain; L=$O/logs
log() { echo "$(date '+%F %T') $*" >> $L/chain.log; }
while [ ! -f $P/pw.done ]; do [ -f $P/STOP ] && { log "STOP"; exit 1; }; sleep 60; done
S=$(tail -1 $P/logs/pw_rest.log); log "builds: $S"
echo "$S" | grep -q "^done {'ok': 2298}" || { log "STOP: not all 2,298 builds ok"; exit 1; }
log "routes: wA $(ls $P/routes/wA | wc -l), wB $(ls $P/routes/wB | wc -l)"
memav() { awk '/MemAvailable/{print int($2/1048576)}' /proc/meminfo; }
guard() { while kill -0 "$1" 2>/dev/null || kill -0 "$2" 2>/dev/null; do
  if [ $(memav) -lt 8 ] || [ -f $P/STOP ]; then log "STOP (MemAvailable $(memav) GB or STOP file): killing PGIDs $*"; kill -TERM -$1 -$2 2>/dev/null; exit 1; fi
  sleep 20; done; }
inputs() {
  cd $W/c10lp-ram106 && M9KC_ROUTES=$R/routes/sA:$R/routes/sgA:$R/routes/sfA:$R/routes/tA:$P/routes/wA M9KC_WORK=$W/c10lp-ram106/out/builds:$R/force2:$R/force:$W/c10lp-rn106/out/builds:$W/c10lp-rw106/out/builds M9KC_OUT=$O/w6_codes_in.json M9KC_MIN=3 python3 mapping/m9kcodes_in.py > $L/in_codes.log 2>&1 || { log "inputs: codes failed"; return 1; }
  cd $R && python3 raminhold_w6.py $O/w6_inhold.json $O/w6_codes_in.json > $L/in_inhold.log 2>&1 || { log "inputs: inhold failed"; return 1; }
  log "inputs: codes + inhold done"
  for c in X13 X25; do RAM_COL=$c python3 -u rampool_w6.py in $O/${c,,}_entry_candidates_w6.json.gz $O/w6_inhold.json $O/w6_codes_in.json > $L/in_pool_$c.log 2>&1 & done; wait
  log "inputs: pools done"; touch $O/inputs.done; }
outputs() {
  cd $R && M9KC_ROUTES=$R/routes/A:$R/routes/gA:$R/routes/fA:$P/routes/wA M9KC_WORK=$W/c10lp-ram106/out/builds:$R/force2:$R/force:$W/c10lp-rw106/out/builds M9KC_OUT=$O/w6_out_codes.json python3 ramout_codes.py > $L/out_codes.log 2>&1 || { log "outputs: codes failed"; return 1; }
  python3 $W/c10lp-ram106/mapping/m9kown.py $W/m9k-run/codes/table_20dfaa0.jsonl.gz $O/w6_out_codes.json $O/w6_out_codes_own.json > $L/out_own.log 2>&1 || { log "outputs: own failed"; return 1; }
  python3 ramout_check.py $O/w6_out_codes_own.json $O/w6_out_check.json > $L/out_check.log 2>&1 || { log "outputs: check failed"; return 1; }
  python3 ramoutentry_w6.py $O/w6_out_entry.json.gz > $L/out_entry.log 2>&1 || { log "outputs: entry failed"; return 1; }
  log "outputs: codes, own, check, entry done"
  for c in X13 X25; do RAM_COL=$c python3 -u rampool_out_w6.py out $O/${c,,}_out_candidates_w6.json.gz $O/w6_out_entry.json.gz $O/w6_codes_in.json > $L/out_pool_$c.log 2>&1 & done; wait
  log "outputs: pools done"; touch $O/outputs.done; }
log "start"
setsid bash -c "$(declare -f log inputs); W=$W R=$R P=$P O=$O L=$L; inputs" & PI=$!
# the output pools read the new input codes file (as outallq read c3x13's): start outputs after the inputs' codes step
while [ ! -s $O/w6_codes_in.json ] && kill -0 $PI 2>/dev/null; do sleep 30; done; sleep 5
setsid bash -c "$(declare -f log outputs); W=$W R=$R P=$P O=$O L=$L; outputs" & PO=$!
guard $PI $PO
log "end: inputs.done $([ -f $O/inputs.done ] && echo yes || echo no), outputs.done $([ -f $O/outputs.done ] && echo yes || echo no)"
touch $O/chain.done
