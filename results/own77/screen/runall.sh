#!/bin/bash
cd /home/kalle/claude-c10lp-workdir/own77/screen
seq 1 161 | nice -n 19 xargs -P 3 -I{} sh -c '[ -s chunk_{}.json ] || python3 chunk.py {} 162' >> runall.log 2>&1
echo "done $(date +%T)" >> runall.log
