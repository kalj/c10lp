#!/bin/bash
# carryflow step 1 (Tycho, 31 Dec): the original UART (registers that start at 1 left as in the source) on
# research/100-bench 97aebfc; default regions (b0) and the ten boxes; patched nextpnr (placer-region.patch)
W=/home/kalle/claude-c10lp-workdir; C=$W/c10lp-cf; D=$W/cf-run
for spec in b0: b1:5,6,10,9 b2:26,1,33,3 b3:35,25,40,28 b4:2,20,9,22 b5:26,11,33,15 b6:10,14,17,19 b7:1,24,8,28 b8:19,8,29,15 b9:1,1,10,8 b10:3,12,12,22; do
  n=${spec%%:*}; box=${spec#*:}; t=uart_orig_$n
  while [ $(awk '/MemAvailable/{print int($2/1048576)}' /proc/meminfo) -lt 16 ] || [ -e $W/HOLD ]; do sleep 20; done
  sed "s/^module uart_loop(/module $t(/" $D/uart/uart_orig.v > $C/out/$t.v
  R=""; [ -n "$box" ] && R="C10LP_REGIONS=$box"
  setsid bash -c "cd $C && exec env C10LP_GOALD=1 NEXTPNR_DIR=$W/nextpnr-bench $R \
    /usr/bin/time -f 'wall %e s, max RSS %M KB' timeout 7200 python3 -u flow/design.py out/$t.v $t --strict" > $D/builds/$n.log 2>&1 &
  sleep 5
done
wait
touch $D/run1.done
