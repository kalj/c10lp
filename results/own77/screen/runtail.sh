#!/bin/bash
# extra screen runner (benny under 50% busy): chunks 120..161 only, 5 at a time, nice 19. runall.sh (1..161, 3 at a
# time) reaches 120 in about an hour and skips every chunk with an output file, so the two never share a chunk.
cd /home/kalle/claude-c10lp-workdir/own77/screen
seq 161 -1 120 | nice -n 19 xargs -P 5 -I{} sh -c '[ -s chunk_{}.json ] || python3 chunk.py {} 162' >> runtail.log 2>&1
echo "done $(date +%T)" >> runtail.log
