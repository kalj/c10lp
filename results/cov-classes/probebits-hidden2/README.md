# probebits-hidden2 (task B): criteria frozen before the runs (2 Jan 2027)

Master 1895d23 worktree, #56's routed file, C10LP_FUZZ_VARY=1. Selection `bsel.py` (seed 20270103); the key (roles, zones, class keys) is written at selection time and not read by the judge or the drivers. Hashes taken before any run (sha256, first 8): KEY 8c1f8a31, hops.json 03aa1244, judge pjB.py 5bc4978a, cross-run check xref.py 62a875b8, driver run.sh 03ee8cf0, pilot loader pj.py c97d02c3.

## Selection (406 PIPs, none from the pilot)
- 300 hidden certified PIPs (C4->R4 120, R4->C4 120, R4->LOCAL_INTERCONNECT 30, R4->R4 30), zones 30 / 42 / 28 within each kind.
- 40 certified 1-bit PIPs whose bit lies inside a certified sibling's bits (same v).
- 62 gap PIPs (no feature bits), same kind × zone mix (rounding gives 62).
- 4 far controls: R4_X5_Y14_N0_I28->C4_X6_Y10_N0_I20 (#60, verified far bit), C4_X37_Y17_N0_I5->R4_X38_Y17_N0_I16, LE_BUFFER_X14_Y28_N0_I9->R4_X14_Y28_N0_I16, LE_BUFFER_X5_Y10_N0_I22->LOCAL_INTERCONNECT_X4_Y10_N0_I11.
- Driver subset: 60 of the hidden whose source wire has ≥ 2 routable certified drivers (forced runs, 6 honoured + 3 controls per driver).

## Zones, side by side
| zone | Tycho's zone() (used for the draw) | my first definition (not used) |
|---|---|---|
| rim | u or v at X ≤ 2, X ≥ 37, Y ≤ 1 or Y ≥ 28 | u or v at X1, X40, Y1 or Y28 |
| next | not rim; u's or v's position, or the one directly left or right of it, is not a LAB position | not rim; u or v in or next to a block column (X13/18/25/34) or within 1 (8 neighbours) of the hole X1-9, Y15-19 |
| interior | the rest | the rest |

Results are also reported by lib/rim.py at_rim (which also counts the hole's class X1-10, Y13-21), since certification follows it: hidden 93 at_rim, 207 not.

## What this round covers
The gap (docs/goal_d/existence* observed − certified − d1 exclusions − #56's entry, without feature bits) is 493,632 PIPs on today's master. Outside this round: 147,078 of other kinds + 876 of the four kinds not in the routed file = 147,954; results say nothing about them. The d1_excluded "excluded" list has 0 PIPs in observed − certified.

## Runs
Two runs differing beyond the seed: A = --nets 20 --pack 5, B = --nets 30 --pack 4; 12 honoured + 6 controls per PIP each. Judge per run (pjB.py, the pilot's search unchanged):
- answer: ≥ 10 honoured, ≥ 5 controls, no far bit; the bits in the near box.
- flagged: ≥ 1 far bit (outside the near box, or outside the frame/row map: far_unmapped). A flag is refuted only by an honoured build of the OTHER run with the bit off and the PIP's answer bits set (xref.py); otherwise the PIP stays unanswered. False-alarm rate = refuted flags / flags.
- subsets: 5 draws of 8 honoured / 4 controls per PIP, compared to the full answer.
- answers and cross-run checks are hashed before the key is opened and before the planted pass.

## Planted far bits (separate pass, after the answers are hashed)
For every hidden PIP with 2 feature bits, the near box leaves out one true bit (PJB_PLANT). Pilot test: 35 of 35 flagged, 335 others unchanged.

## Criteria
1. Hidden: 0 with a missing bit (the answer lacks a true bit), over both runs.
2. Hidden: at most 1 in 100 "plus more" (answer has extra bits).
3. Far controls: #60 flagged in both runs; the other three reported (their far bits are not verified as their own).
4. Planted pass: every planted PIP flagged, none answered.
5. Run agreement: ≥ 99% of PIPs answered in both runs give the same answer.
6. Driver subset: per driver, the answer equals the full one.
7. Extra corpus bits (the pilot's fixed sweep, by source wire): an extra bit not refuted by an honoured build is "not settled"; set in no control = missing-bit candidate → stop and report.
8. Reported, not a criterion: flags without a plant, refuted / not refuted; results by kind, zone and at_rim.

Names and counts only; no bit positions.

## Changed after freezing (2 Jan, before the runs started)
- about 01:37: unmapped far bits are kept as far (far_unmapped) with raw offsets, so the other run can refute them (xref.py). Reason: the pilot's 17 flags (7 in A, 10 in B) had 16 bits outside the frame/row map.
- about 01:39 (Tycho's hypothesis, tested): those 16 are all bits of a frame's 2 CRC bytes; the stored CRC equals crc16 of the frame's data in 2,664 of 2,664 pilot builds for each; 20 random data offsets were all recognised as data. A CRC bit is computed from other bits and cannot be a PIP's feature bit, so the judge now leaves frame CRC bytes out of every reading (crc_dropped). Pilot rerun with it: A 367 answered, 0 flagged, 3 no answer; B 365 answered, 1 flagged (the mapped bit of R4_X20_Y8_N0_I9->C4_X21_Y9_N0_I7, refuted by A 8/11), 4 no answer.
- The cross-run rule (Tycho): a flag is refuted only by an honoured build of the other run with the bit off and the answer bits set; otherwise the PIP stays unanswered. In the pilot 16 of 17 flags were refuted that way; the 17th (R4_X32_Y14_N0_I8->C4_X33_Y10_N0_I18) is a CRC bit.
- Workers 12 per run (timing batch: 40 PIPs, A 145 builds in 539 s, B 180 builds in 605 s, peak RSS about 3 GB each, run side by side).
