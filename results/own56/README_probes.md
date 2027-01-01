# #56: six LE -> R4 re-probes and the pilot (1 Jan 2027)

Records here are cut to counts and verdicts (no codes, observations or cell lists). Full records stay on benny.

## le6/: the six LE_BUFFER X32 -> R4 X28 switches of r3-284
- Worktree c10lp-le56 at master 86261969 with the pre-cut r3-282 entry files (codes 2bfa640b, keys 297eb598); the six codes are the same in r3-282 and the current entry. sdecode: 613,340 strict switches.
- Command: `tiersample.py --farspan 4 --hops hops6.json --keys 6 --builds 12 --controls 8 --workers 8 --pack 1 --seed 106101`. No planner option.
- Result: all 6 **confirmed**. Each has 12 honoured builds, no extra cell, far cells refuted, and 3 to 6 usable controls (LE_BUFFER_X32_Y5_N0_I22->R4_X28_Y5_N0_I24 has 3).
- r3-284's two "possible extra cell" verdicts (Y6 and Y21) had no usable control. With 6 and 5 controls, no cell comes with the switch.

## pilot/: #56 pilot, 20 "first" targets + the #60 control
- Worktree c10lp-own56 at master 86261969, entry56 = 0b55829's files (codes 2063064ba4d2, keys 405b8f1ff6ff), C10LP_ENTRY56=1.
- Command: `tiersample.py --farspan 4 --hops pilot.json --keys 21 --builds 10 --controls 4 --pack 5 --workers 8 --seed 107001`. Sample seed 5602. No planner option (r3-288's planner).
- Result: 19 of 20 **confirmed** (far cells refuted, 3-4 controls each).
- 1 not measured: R4_X31_Y28_N0_I28->C4_X32_Y24_N0_I20 (no path in all 14 builds).
- The #60 control gave its expected "code cell not set" / far cell the code lacks.
- 0 contradicted. 59 builds, 8.6 min.
- Groups (groups.py): hole if either end is in the hole class; else rim by lib/rim.at_rim (either end); else "next" if either end is in an M9K/multiplier column; else interior. This is not Tycho's rim cut (X1-2, X4-5, X37-40, Y1, Y28).
- reach.py (planning only, 200 random "first" targets):
  - plannable with r3-288's planner: 192/200
  - plannable with C10LP_FUZZ_ROUTED_FILE: 200/200
  - plannable with C10LP_FUZZ_TRANSLATE: 200/200

## rel64/: the 64 released switches (own56/released64.json) + the #60 control
- Worktree c10lp-rel64 at master 86261969, default table (no ENTRY56); sdecode: 602,727 strict switches.
- Command: `tiersample.py --farspan 4 --hops hops65.json --keys 65 --builds 10 --controls 4 --pack 5 --workers 8 --seed 107101`. No planner option.
- Result: 63 of 64 **confirmed** with far cells refuted. 0 contradicted.
- LE_BUFFER_X24_Y4_N0_I16->C4_X23_Y5_N0_I6 is "far side not measured": 10 honoured builds, but only 1 usable control.
- The #60 control gave its expected verdict.
- Usable controls per switch: 4 for 31, 3 for 28, 2 for 5, 1 for 1.
