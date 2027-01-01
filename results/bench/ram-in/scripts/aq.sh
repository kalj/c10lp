#!/bin/bash
# RAM outputs (Tycho 1 Jan): ramp:sdpoldq (0294b86), seeds 1000-1059; X13 Y9-Y11 first (then stop for the third-cell check)
R=/home/kalle/claude-c10lp-workdir/ram106-run; cd $R
RAMP_MODE=sdpoldq NPAR=20 python3 -u ramp2.py X13_Y9,X13_Y10,X13_Y11 1000 1059 > logs/aq_x13a.log 2>&1 && RAMP_MODE=sdpoldq python3 conv2.py X13_Y9,X13_Y10,X13_Y11 > logs/aq_conv13a.log 2>&1 && touch aq_x13a.done
