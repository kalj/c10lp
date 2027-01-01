# rel179: the 179 "unprobed" released switches (results/own56/released403.json) at their own position (1 Jan 2027)

- Setup:
  - Worktree c10lp-rel64 (master 86261969, default table, no entry flag); sdecode 602,727 strict switches.
  - C10LP_FUZZ_ROUTED_FILE=bprobe-run/routed_hops.json.
- Command: `tiersample.py --farspan 4 --hops hops180.json --keys 180 --builds 10 --controls 4 --pack 5 --workers 8 --seed 107201`.
  - hops180 = the 179 + the #60 control.
  - LE_BUFFER_X24_Y4_N0_I16->C4_X23_Y5_N0_I6, rel64's 1-control switch, is one of the 179.
  - Seed 107201 is also own56 chunk01's. That's harmless: different worktree and list.
- Result: **179 of 179 confirmed**, far cells refuted. 0 contradicted, 0 not measured. 504 builds, 32 min.
- LE_BUFFER_X24_Y4_N0_I16->C4_X23_Y5_N0_I6: confirmed with 4 controls (10 honoured builds).
- The #60 control gave its expected "code cell not set" / far cell the code lacks.
- Usable controls per switch: 4 for 145, 3 for 33, 2 for 2. Every switch has at least 2.
- Records are cut to counts and verdicts (cut.py); full records stay on benny.
