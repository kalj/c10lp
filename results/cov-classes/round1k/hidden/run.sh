#!/bin/bash
cd /home/kalle/claude-c10lp-workdir/c10lp-us978; export C10LP_GOALD=1 C10LP_INDEX=/home/kalle/claude-c10lp-workdir/c10lp/out/corpus_index.pkl; ulimit -v 20971520
/usr/bin/time -f "%M KB %e s" python3 -u /home/kalle/claude-c10lp-workdir/hidden-run/hidden.py /home/kalle/claude-c10lp-workdir/reuse-r4c4-run/ccin > /home/kalle/claude-c10lp-workdir/hidden-run/logs/r4c4.log 2>&1
HID_VERDICTS=cconf2.json /usr/bin/time -f "%M KB %e s" python3 -u /home/kalle/claude-c10lp-workdir/hidden-run/hidden.py /home/kalle/claude-c10lp-workdir/reuse-run > /home/kalle/claude-c10lp-workdir/hidden-run/logs/reuse.log 2>&1
HID_VERDICTS=cconf2.json /usr/bin/time -f "%M KB %e s" python3 -u /home/kalle/claude-c10lp-workdir/hidden-run/hidden.py /home/kalle/claude-c10lp-workdir/reuse4-run > /home/kalle/claude-c10lp-workdir/hidden-run/logs/reuse4.log 2>&1
touch /home/kalle/claude-c10lp-workdir/hidden-run/done
