# #102: far-span probes of the held entered switches at their own positions (zen's half), 2026-12-28

Input `ph_local_NN.json` (480 switches + the #60 control R4_X5_Y14_N0_I28->C4_X6_Y10_N0_I20, caught in each chunk);
command in `run.sh` (`tiersample.py --farspan 4 --hops ... --builds 6 --pack 5 --workers 8`, default goal-D settings);
result `tp_ph_local_NN.json.gz` (per switch: position, builds, honoured, observations, controls, far sets, verdict, far verdict).

Release rule (Kepler on #102): verdict `confirmed` AND far verdict `not with the hop (refuted)` or `in every control (u's)`,
at the switch's own position, with >= 2 controls. Everything else stays held.

| Chunk | Probed | Result | Clean (released) | Not clean (held) | No result (held) | Controls per released switch |
|---|---|---|---|---|---|---|
| 01 | 480 | 441 | 387 | 54 (41 far side not measured, 8 too few honoured, 4 not measured, 1 possible extra cell) | 39 | 2 (all 387) |
| 02 | 480 | 432 | 391 | 41 (28 far side not measured, 9 too few honoured, 2 not measured, 1 possible extra cell, 1 far side undecided) | 48 | 2 (all 391) |

No "code lacks a far cell" in either chunk (only the control).
