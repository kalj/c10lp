#!/bin/bash
# #106 narrow RAM corpus, set 1: 13 sizes x 6 positions x seeds 200-205 (same seeds as the sdpold builds, for the comparison)
cd /home/kalle/claude-c10lp-workdir/rn106-run
NPAR=6 timeout 14400 python3 -u ramn.py 1x512,2x512,4x512,8x512,9x512,9x256,9x128,9x64,9x32,8x256,8x128,8x64,8x32 X13_Y9,X13_Y10,X13_Y11,X25_Y9,X25_Y10,X25_Y11 200 205 > logs/rn1.log 2>&1; touch rn1.done
