#!/bin/bash
# #115: the UART benchmark boxes on research/115-diagnosis (place-only diagnosis failure widened like any placement failure)
W=/home/kalle/claude-c10lp-workdir; C=$W/c10lp-115; D=$W/115-run
for spec in b3:35,25,40,28 b6:10,14,17,19 b10:3,12,12,22 b1:5,6,10,9 b5:26,11,33,15 b8:19,8,29,15; do
  n=${spec%%:*}; box=${spec#*:}; t=uart_loop_$n
  sed "s/^module uart_loop(/module $t(/" $W/bench-run/uart/uart_bench.v > $C/out/$t.v
  setsid bash -c "cd $C && exec env C10LP_GOALD=1 NEXTPNR_DIR=$W/nextpnr-bench C10LP_R1_MAXARCS=600 C10LP_REGIONS=$box \
    /usr/bin/time -f 'wall %e s, max RSS %M KB' timeout 7200 python3 -u flow/design.py out/$t.v $t --strict" > $D/builds/$n.log 2>&1 &
  sleep 2
done
wait
