#!/bin/bash
# near re-pass (05:35, idle CPU): the 174 near keys of probe303 batches 0-5 left "not measured", "too few honoured" or
# confirmed with < 6 honoured; one tiersample --near batch, fresh seed 304000, same settings/env; until 07:15.
W=/home/kalle/claude-c10lp-workdir; C=$W/c10lp-r3-303; D=$W/r3-303-run; L=$D/logs
log() { echo "$(date '+%F %T') $*" >> $L/probe.log; }
memav() { awk '/MemAvailable/{print int($2/1048576)}' /proc/meminfo; }
export C10LP_GOALD=1 C10LP_RIM_RULE=0 C10LP_PREFER=$D/prefer303.json; unset C10LP_ENTRY56
END=$(date -d '07:15' +%s); left=$(( END - $(date +%s) ))
[ -f $W/HOLD ] && { log "near_r: HOLD, not starting"; exit 1; }
python3 -c "import json;json.dump(json.load(open('$D/probe303r_lists.json'))['near'],open('$D/p303_near_r.json','w'))"
A="--near $D/p303_near_r.json --keys 200 --builds 8 --controls 2 --pack 5 --workers 5 --seed 304000 --out out/probe303_near_r.json"
mkdir -p $C/out/probe303_builds/near_r
( cd $C && setsid nice -n 10 env C10LP_FUZZ=$C/out/probe303_builds/near_r bash -c "echo \$\$ > $L/pg_near_r; ulimit -v 12582912; exec timeout $left python3 -u mapping/tiersample.py $A" > $L/probe_near_r.log 2>&1 ) &
sleep 3; G=$(cat $L/pg_near_r); log "near_r batch start PGID $G: $A"
while ps -eo pgid | grep -qx " *$G"; do sleep 20; [ $(memav) -lt 15 ] && { log "near_r: MemAvailable < 15 GB: stopping PGID $G"; kill -TERM -$G; }; done
wait; log "near_r batch done: $(tail -1 $L/probe_near_r.log | cut -c1-200)"
