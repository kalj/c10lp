#!/bin/bash
# hold-run/sta/runall.sh: copy each design's ycheck work dir (designs.txt) to hold-run/sta/<design>, run quartus_sta hold.tcl there (4 at once).
H=/home/kalle/claude-c10lp-workdir/hold-run/sta; QS=/home/kalle/intelFPGA_lite/21.1/quartus/bin/quartus_sta
one() { n=$1; d=$2; [ -f $H/$n/sta.out ] && grep -q "successful" $H/$n/sta.out && return; [ -e $H/$n ] || cp -rp "$d" $H/$n; cp $H/hold.tcl $H/$n/; ( cd $H/$n && timeout 900 $QS -t hold.tcl > sta.out 2>&1 ); echo "$(date +%T) $n rc=$? paths $(grep -c '^P' $H/$n/sta.out)" >> $H/runall.log; }
export -f one; export H QS
awk '{print $1, $2}' $H/designs.txt | xargs -P 4 -n 2 bash -c 'one "$0" "$1"'
touch $H/runall.done
