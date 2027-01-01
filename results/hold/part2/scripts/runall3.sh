#!/bin/bash
# hold-run/sta_we/runall.sh: for each design with a registered one-R4 write-enable branch (we_designs.txt): copy its ycheck work dir here,
# run we.tcl (hold paths into every porta_we_reg with arrival points, 3 corners), 6 at once. Copies kept (scratch, 3.4 MB each).
H=/home/kalle/claude-c10lp-workdir/hold-run/sta_we; QS=/home/kalle/intelFPGA_lite/21.1/quartus/bin/quartus_sta
one() { n=$1; d=$2; [ -f $H/$n/we.out ] && grep -q "successful" $H/$n/we.out && return; [ -e $H/$n ] || cp -rp "$d" $H/$n; cp $H/we.tcl $H/$n/; ( cd $H/$n && nice -n 5 timeout 600 $QS -t we.tcl > we.out 2>&1 ); echo "$(date +%T) $n rc=$?" >> $H/runall3.log; }
export -f one; export H QS
awk '{print $1, $2}' /home/kalle/claude-c10lp-workdir/hold-run/we_designs_nonreg.txt | xargs -P 6 -n 2 bash -c 'one "$0" "$1"'
touch $H/runall3.done
