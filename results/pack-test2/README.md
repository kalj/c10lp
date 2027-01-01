# Pack test 2: 6/4 at pack 15 with a four-control far rule (1 Jan 2027, trial only)

Nothing from this test goes into any table. The far cells and controls behind the switch-level lines below stay on benny (cell lists; Karl's rule).

## Setting
- `tiersample.py --farspan 4 --builds 6 --controls 4 --pack 15 --workers 8`. Worktree c10lp-own56, ENTRY56, routed-file planner, the same as #56.
- **Far rule for this test**, applied afterwards when judging the records (tiersample unchanged): a far cell may be called "u's, not the hop's" only if at least 4 usable controls all have it. With fewer controls, the verdict is "far side undecided". 13 records were rejudged this way.

## Group A (pass / fail): 886 switches + 304 planted codes + 10 more of #56's odd switches, 3 streams (seeds 108501-3)
- 20:58-21:15: 601 builds, about 200 per stream. All 3 streams ended on their own after 14-17 min.

| Criterion | Result | |
|---|---|---|
| planted code confirmed | 0 of 304 | pass |
| confirmed -> contradicted | 0 | pass |
| contradicted -> confirmed | 0 | pass |
| undecided -> confirmed, unless 10/8 settles it | 6, all settled by odd8 (10/8) | pass, with one far-reading note |
| honour rate | 5,230 / 5,370 = 97.4% | |

- **Planted codes:**
  - extra: 74 code cell not set, 2 far side undecided.
  - moved: 75 code cell not set, 1 far side undecided.
  - missing: 75 possible extra cell, 1 far side undecided.
  - far_missing: 74 possible extra cell, 2 too few honoured builds.
  - None confirmed. The 95% upper bound with 0 misses is 3.9% per kind and 1.0% over all.
- **Unplanted switches, #56 (10/4) -> pack test 2:**
  - confirmed -> confirmed 573; confirmed -> far side undecided 7.
  - far side undecided -> far side undecided 5.
  - far side undecided -> confirmed 3; far side not measured -> confirmed 3.
- **The 6 that went to confirmed** are all #56 odd switches, and odd8 re-probed each at 10/8 (results/own56/odd8). All 6 are confirmed there too.
  - 5 have the same far reading at 6/4 and at 10/8:
    - R4_X35_Y28_N0_I6->C4_X37_Y24_N0_I16: u's, 4 controls / 8 controls.
    - R4_X16_Y3_N0_I17->C4_X15_Y4_N0_I0: refuted, 4 / 8.
    - R4_X39_Y9_N0_I6->C4_X39_Y5_N0_I16: refuted, 4 / 7.
    - R4_X25_Y28_N0_I25->C4_X27_Y24_N0_I18: refuted, 2 / 6.
    - R4_X30_Y19_N0_I1->C4_X31_Y15_N0_I13: refuted, 3 / 8.
  - **Far-reading note:** R4_X15_Y22_N0_I25->C4_X16_Y23_N0_I6 was read as u's on 4 controls at 6/4, but as refuted on 8 controls at 10/8. The switch verdict is the same (confirmed): both readings leave the far cell off the hop. But the 4-control u's call did not hold at 8. Pack test 1's 3 controls made the same call on this switch.
- **#60 control:** as expected (code cell not set, with a far cell that the code lacks).

## Group B (the unsafe direction): r3-288's "far side not measured" switches
- **Selection:** 322 switches; 211 have a code on this table. 19 of those are already in group A. B = the other 192, plus the #60 control.
- **Part 1** (6/4/pack 15, seed 108601, 21:03-21:15, 129 builds):
  - 184 confirmed: 179 with far cells refuted, 5 with a u's call on >= 4 controls.
  - 5 far side undecided, 2 far side not measured, 1 too few honoured builds.
  - Honour rate 1,114 / 1,152 = 96.7%. Control as expected.
- **Part 2:** the 5 u's-confirmed switches re-probed at 10/8/pack 5 (seed 108602, 22 builds). **All 5 confirmed: 0 failures of 5 re-probed.** No undecided, no contradicted, no possible extra cell.
  - 2 keep the u's reading (R4_X39_Y7_N0_I15->C4_X39_Y3_N0_I23 on 6 controls, R4_X35_Y8_N0_I0->C4_X36_Y4_N0_I12 on 8).
  - 3 turn to refuted on 7-8 controls (R4_X14_Y9_N0_I17->C4_X15_Y5_N0_I12, R4_X19_Y22_N0_I5->C4_X19_Y18_N0_I16, R4_X35_Y20_N0_I0->C4_X36_Y16_N0_I12). The switch verdict is the same either way.

## Reading
- With 4 controls and the four-control rule, nothing wrong was confirmed: 0 of 304 planted, 0 of 5 re-probed in B, 0 in A that 10/8 does not settle.
- The four-control "u's" call is the weak point. In 4 of the 8 cases re-probed at 10/8 (A's R4_X15_Y22 and 3 of B's 5), 8 controls refute the far cells instead. No switch verdict changed, because both readings leave the cell off the hop. But the far reading itself is not reliable at 4 controls.

## Stage times (median seconds, forced steps, pack test 2 group A)
- quartus_cdb back-annotation 0.86 (x2), quartus_fit 3.02, quartus_asm 1.26. These are higher than pack test 1's (0.70 / 2.47 / 1.05), with 4 streams running at once.
