cd /home/kalle/claude/vidor4000/c10lp-local/wt/wideram
T=$CLAUDE_JOB_DIR/tmp
cp $T/seqeq_m.py $T/seqeq_m_frozen.py
seq 100 139 | xargs -P 5 -I{} sh -c 'n=$(ls $CLAUDE_JOB_DIR/tmp/m2done_* 2>/dev/null | wc -l); [ $n -ge 12 ] || { timeout 3600 python3 $CLAUDE_JOB_DIR/tmp/mutseq2.py {} > $CLAUDE_JOB_DIR/tmp/m2_{}.log 2>&1; r=$?; [ $r = 3 ] || echo $r > $CLAUDE_JOB_DIR/tmp/m2done_{}; }'
for f in $T/m2done_*; do i=${f##*_}; echo "$i (exit $(cat $f)): $(grep -o 'mutation: .*' $T/m2_$i.log | cut -c1-110) | $(grep -o 'cycles with a difference: [0-9]*\|outputs that can differ: [0-9]*' $T/m2_$i.log | tr '\n' ' ')"; done; date
