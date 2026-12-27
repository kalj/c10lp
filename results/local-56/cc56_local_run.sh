cd /home/kalle/dev/fpga/vidor4000/c10lp; export C10LP_GOALD=1; J=/home/kalle/.claude/jobs/0dca02a8/tmp
# #56 entry: corpus check of the 5,658 candidate muxes, once on the local corpus index, once on #56's aimed-build index;
# a flag in either run keeps a mux out (entry71's rule); 2x-time stop: est. ~10 min each
$J/peak.sh timeout 3600 python3 mapping/corpuscheck.py --entry out/entry56_candidates.json --target R4 --out $J/cc56/local/corpuscheck_chunk01.json.gz > $J/cc56/local.log 2>&1
C10LP_INDEX=$J/s56/index2.pkl $J/peak.sh timeout 3600 python3 mapping/corpuscheck.py --entry out/entry56_candidates.json --target R4 --out $J/cc56/aimed/corpuscheck_chunk01.json.gz > $J/cc56/aimed.log 2>&1
