#!/bin/bash
# companion scan + rate test of the 1,983 LE_BUFFER->C4 hops newly in after the osel step (Tycho 31 Dec)
W=/home/kalle/claude-c10lp-workdir; cd $W/ev2-run/os1
echo "$(date '+%F %T') cscan start" >> os1.log
nice -n 15 python3 $W/cs1-run/cscan.py hops.json cs.json --nw 6 > cs.log 2>&1; echo "$(date '+%F %T') cscan rc=$?" >> os1.log
python3 $W/cs1-run/verdict2.py cs.json cs_v2.json > /dev/null 2>&1; echo "$(date '+%F %T') verdict2 rc=$?" >> os1.log
cd $W/c10lp-rt && RT_DIR=$W/ev2-run/os1 RT_CORPUS=$W/c10lp/out/fuzz_corpus nice -n 15 python3 mapping/ratetest/scan.py all 8 $W/ev2-run/os1/full.pkl > $W/ev2-run/os1/rt.log 2>&1; echo "$(date '+%F %T') ratetest scan rc=$?" >> $W/ev2-run/os1/os1.log
cd $W/ev2-run/os1 && python3 $W/c10lp-rt/mapping/ratetest/judge.py full.pkl 10 > judge.log 2>&1; echo "$(date '+%F %T') judge rc=$? all done" >> os1.log
