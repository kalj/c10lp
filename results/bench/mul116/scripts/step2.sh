#!/bin/bash
# #116 bisect step (goal-D mode, mul only): 0 = good (identical), 1 = bad (Quartus sets (946, 190, 6), ours not), 125 = skip
W=/home/kalle/claude-c10lp-workdir; B=$W/b116o; cd $B/c10lp
c=$(git rev-parse --short HEAD)
if git merge-base --is-ancestor d6ed0dc HEAD; then src=$W/nextpnr-f1; else src=$W/nextpnr; fi
cp -p $src/build/nextpnr-himbaechel $B/nextpnr/build/nextpnr-himbaechel
for f in $(cat $W/fill-run/copy.txt); do [ -e "$f" ] || { mkdir -p "$(dirname $f)"; cp -p "$W/c10lp-bench/$f" "$f" 2>/dev/null; }; done
rm -f out/chipdb-10CL016.bba out/chipdb-10CL016.bba.fp
C10LP_GOALD=1 make chipdb > $B/chipdb_$c.log 2>&1 || { echo "$c chipdb failed -> skip" >> $B/bisect.log; exit 125; }
C10LP_GOALD=1 timeout 1800 python3 flow/design.py examples/mul.v mul > $B/design_$c.log 2>&1
l=$(grep "core bits differing" $B/design_$c.log)
echo "$c $(basename $src) | $l" >> $B/bisect.log
[ -z "$l" ] && exit 125
echo "$l" | sed "s/.*Quartus//" | grep -q "(946, 190, 6)" && ! echo "$l" | sed "s/Quartus.*//" | grep -q "(946, 190, 6)" && exit 1
echo "$l" | grep -q "core bits differing 1 |" && exit 0
exit 125
