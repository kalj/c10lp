#!/bin/bash
# Tycho 1 Jan 06:20: for batch 1's 54 "Routing design failed" at X13_Y11, rerun nextpnr (seed 1, the same arguments as romval,
# in c10lp-ram106 with nextpnr-rv106) with --debug and count the routes per net after "Routing..": the ramentry_<PIN> nets rerouted
# most are the contested pins (nextpnr names no unroutable net; Router1 stops after 600 arc routes).
# Placement as romval's first region (C10LP_REGION = box(X13_Y11)) and the saved cell regions (out/npnr_<top>_io_regions.json, the last round's).
W=/home/kalle/claude-c10lp-workdir; O=$W/rnv106-run/unrt; cd $W/c10lp-ram106
export C10LP_GOALD=1 C10LP_RAM106=1 NEXTPNR_DIR=$W/nextpnr-rv106 C10LP_REGION=5,7,21,15   # romval box(X13_Y11), first round
python3 -c "
import json; d=json.load(open('out/ramval_b1.json'))
print('\n'.join(k for k,v in sorted(d.items()) if not v['certified'] and v.get('why','').strip()=='1 warning, 1 error'))" > $O/list.txt
one() { C10LP_CELL_REGIONS=out/npnr_$1_io_regions.json nice -n 10 timeout 900 $W/nextpnr-rv106/build-strict/nextpnr-himbaechel --device 10CL016 --json out/npnr_$1.json --pre-place $W/c10lp-ram106/nextpnr/region_row.py --freq 100 --seed 1 --router router1 --timing-allow-fail --write /tmp/claude-1001/s/544457267977/scratchpad/unrt_$1.json --router1-max-arcs 600 --debug 2>&1 | awk '/^Info: Routing\.\./{on=1} on && /^Routing arc/{print $6} /Routing design failed/{print "FAILED"}' | sort | uniq -c > $O/$1.cnt; }
export -f one; export W O
xargs -P 4 -I{} bash -c 'one {}' < $O/list.txt
touch $O/done
