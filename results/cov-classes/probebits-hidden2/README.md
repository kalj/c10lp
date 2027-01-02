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

## Results, first pass (answers hashed 02:35:47, logs/answers_hashed.txt; key opened after)
Run A: 1,456 builds in 2,677 s; run B: 1,819 builds in 3,291 s; 12 workers each, side by side, peak RSS 6.3 / 6.4 GB. About 90 CPU-s per PIP and run on this mix; planning ~8 / ~12 min single-threaded.

1. Hidden, 0 missing: **PASS**. A: 291 answered, all exactly the certified bits. B: 290 answered, all exact.
2. Hidden, plus more ≤ 1/100: **PASS**, 0 in both runs.
3. Far controls: **FAIL** as written. R4_X5_Y14_N0_I28->C4_X6_Y10_N0_I20 (#60) is answered, not flagged, in both runs (A 17 honoured / 6 controls, B 22 / 13), with 1 bit, "different" from this checkout's (old) model bit, which is hopsolve's first bit.
   - Open point, partly settled below: hopsolve gives #60 two bits. The answer is the second. The first is off in 10 of 17 (A) and 12 of 22 (B) honoured builds, and in no control. Wherever it is set, the next PIP C4_X6_Y10_N0_I20->C16_X6_Y0_N0_I0 is routed and its model bits hold it. So the PIP doesn't need it; the judge's answer stands. Its far bit lies inside pjB's near box, so pjB cannot flag it.
   - C4_X37_Y17_N0_I5->R4_X38_Y17_N0_I16: answered = certified in both. LE_BUFFER_X14_Y28_N0_I9->R4_X14_Y28_N0_I16: answered = certified in B, no answer in A (4 controls). LE_BUFFER_X5_Y10_N0_I22->LOCAL_INTERCONNECT_X4_Y10_N0_I11: no honoured build in either run.
4. Planted pass: **PASS**. 229 hidden 2-bit PIPs planted. In each run 228 flagged, 1 no answer (no honoured build), 0 answered; the 177 others unchanged.
5. Run agreement: **PASS**. 386 of 386 PIPs answered in both runs give the same bits (hidden 285, siblings 40, gap 59, controls 2).
6. Driver subset: not run yet. In-run splits by driver (≥ 6 builds): 21 same, 2 plus more.
7. Extra corpus bits: **no missing-bit candidate**.
   - Sweep over the corpus index, answers of run A: 21 gap, 40 hidden, 6 siblings and 1 control have an extra bit.
   - Settled from both runs' builds: 14 gap, 16 hidden, 3 siblings and 1 control fully as companions' bits (off in an honoured build with the answer set). The rest (7 gap, 24 hidden, 3 siblings) also have bits set in every honoured build, but every such bit is set in every control of both runs (source wire's). None is set in no control or in only some.
   - Plant (one true bit of each 2-bit answer, 245): found again by the sweep 245 of 245, and in the settling it lands in the second group with no control every time.
8. Flags without a plant: 1 of 812 PIP-runs (C4_X6_Y20_N0_I20->R4_X7_Y21_N0_I15, hidden, B, 6 honoured, a mapped bit), refuted by A (off in 2 of 6 honoured with the answer). False-alarm share: 1 refuted of 1.

- Subsets 8 / 4: 4,020 of 4,020 the same as the full answer.
- Siblings: 40 of 40 exact in both runs.
- Not answered (not counted as answers), run A 13: hidden 9 (C4->R4 rim 4, interior 2 of which 1 at_rim; R4->C4 rim 2; R4->R4 rim 1), gap 2 (R4->C4 next 1, rim 1), controls 2 (the LE_BUFFER ones). 8 of the 11 non-control ones are at_rim. Run B 12: hidden 9 (R4->R4 rim 2, interior 2 of which 1 at_rim; R4->C4 rim 1, interior 2; C4->R4 rim 1, interior 1), gap 2 (R4->C4 rim), control 1. Reasons: fewer than 10 honoured builds or fewer than 5 controls.
- Dropped since a control has it (Tycho's check): bits set in all honoured builds and in some but not all controls: 1 bit in 1 hidden PIP in A, none in B. Not a true bit, and outside v's mux block (the frame × row box of the certified bits into v). All other dropped bits are set in every control (always-on).

## Second pass (b), named, defined before it runs
Same builds and the same judge, with a narrower near box: the one LAB block tiersample reads at v's anchor (frames f0 − 22 … f0 + 26, rows l0 − 68 … l0 + 3, its --farspan 0). Everything outside is far. To report: #60 flagged or not; hidden flagged / answered / exact; gap flagged. It does not replace the first pass's result.

## open978 batch 3 (forced drivers)
Neither R4_X22_Y3_N0_I21 nor R4_X4_Y2_N0_I15 has a certified driver, so two uncertified routed drivers were forced. R4_X22_Y3_N0_I21->C4_X23_Y0_N0_I13: clean (12 honoured, far bits off in all). R4_X4_Y2_N0_I15->C4_X6_Y0_N0_I44: open (5 honoured, far bits set in all 5). #60 control: needed, as always. Since the forced drivers are uncertified, "needed" / "open" can't be told from the driver's own bits: both stay not settled and uncertified.

## Second pass (b): results
- R4_X5_Y14_N0_I28->C4_X6_Y10_N0_I20 (#60): flagged in both runs.
- Hidden: A 187 flagged / 107 answered, all exact / 6 no answer; B 188 / 108 exact / 4.
- Gap: 41 flagged / 20 answered in both runs. Siblings: 8 flagged / 32 exact.
- In every flagged hidden PIP, the far bit includes the PIP's own certified bit, outside v's single LAB block (A: C4->R4 57, R4->C4 118, R4->R4 12). So the one-LAB box flags nearly all known PIPs. It flags #60 only as one of them and is not usable as a far test; the first pass stands.
- #60 under the first pass: the answer (hopsolve's second bit) is set in every honoured build and no control. The old model bit (hopsolve's first) is off in 10 of 17 (A) and 12 of 22 (B) honoured builds and in no control. Where it is set, C4_X6_Y10_N0_I20->C16_X6_Y0_N0_I0 is routed and its model bits hold it. So the judge's answer is right and the old model bit belongs to the next PIP. Criterion 3 stays FAIL as written.

## Criterion 3, final wording (Tycho, 2 Jan ~03:05)
FAIL as written. The premise was wrong: #60's bit lies inside the target wire's own span, so it was never "far" for this judge's box. That far bits are caught rests on the planted pass alone (228 of 229 planted PIPs flagged per run, 1 with no honoured build, 0 answered).

## Fixed step from now on
A bit set in all honoured builds and in some but not all controls is listed and explained before the answer counts (here: 1 of 812 PIP-runs, not a true bit).

## Timing batch C4->R4 (defined before selection and runs)
About 100 gap PIPs of kind C4->R4 only (zones 30 / 42 / 28, new seed, none used before), 8 honoured + 4 controls per PIP, two runs with the same settings as hidden2 (A --nets 20 --pack 5, B --nets 30 --pack 4), 12 workers each, side by side. Purpose: speed at the smaller build count for this kind. Criteria: the two runs agree on every PIP answered in both; no flag left unrefuted by the other run. Judge pjB.py unchanged except the answer threshold (8 honoured / 4 controls instead of 10 / 5). Answers stay local; counts only here.
- Changed before the runs (Tycho, ~03:15): two separate batches of 50, timed per kind, same settings and criteria. C4->R4: 50 gap PIPs, zones 15 / 21 / 14. R4->R4: 50 gap PIPs, both wires interior (X 3-36, Y 2-27); 40 with the wires' anchors 3 columns apart, 10 with other offsets (pools: 26,986 and 6,599). R4->R4 starts when C4->R4 ends.

## Driver subset (criterion 6), 2 Jan ~02:56
60 hidden PIPs whose source wire has ≥ 2 routable certified drivers; pass p forced driver p (open135's fdrv.py), 6 honoured + 3 controls per PIP and pass (108 + 109 builds). pjB unchanged: all "no answer" by its 10 / 5 threshold, so the near sets are compared directly with the certified bits.
- Pass 0: 56 the same (51 with ≥ 6 honoured, 5 with fewer), 1 plus more (R4_X36_Y26_N0_I28->C4_X37_Y27_N0_I8, only 2 controls), 3 flagged, 0 missing.
- Pass 1: 55 the same, 3 flagged, 2 with no honoured build (R4_X13_Y9_N0_I11->C4_X14_Y10_N0_I8, R4_X23_Y27_N0_I32->C4_X23_Y28_N0_I11), 0 missing.
- 52 of 60 measured the same under both drivers; the other 8 had a flag, an extra bit or no build in one pass; 0 missing.
- All 6 flags (C4_X21_Y22_N0_I16->R4_X18_Y25_N0_I33 in both passes; C4_X27_Y20_N0_I22->R4_X28_Y22_N0_I11, R4_X39_Y22_N0_I12->C4_X40_Y23_N0_I9 in pass 0; R4_X13_Y11_N0_I7->C4_X14_Y7_N0_I17, R4_X3_Y11_N0_I4->R4_X7_Y11_N0_I10 in pass 1) are refuted by main run A: the bit is off in 7/11, 9/12, 6/12, 7/11, 6/13, 3/13 honoured builds with the answer set.

## Speed batches at 8 + 4 (2 Jan, 03:05-03:14), results
50 gap PIPs per kind, runs A / B side by side, 12 workers each.
- C4->R4: A 120 builds in 394 s, B 150 in 459 s, peak 3.0 / 3.1 GB. Answered 32 / 34, no answer 17 / 15, flagged 1 / 1. 25 answered in both, all 25 agree.
  - C4_X1_Y19_N0_I21->R4_X2_Y21_N0_I12's flag is refuted by the other run.
  - C4_X5_Y16_N0_I12->R4_X6_Y20_N0_I8's flag (source wire in the hole) is not refuted, so "no flag left unrefuted" fails for 1 PIP; it stays unanswered.
  - Drawn over all zones including the rim.
- R4->R4: A 120 builds in 390 s, B 150 in 454 s, peak 2.9 / 3.0 GB. Answered 42 / 38, no answer 8 / 10, flagged 0 / 2 (both refuted by A). 30 answered in both, all 30 agree.
- Rate (corrected after Tycho): hidden2 did 812 PIP-runs in 3,291 s, about 890 an hour; these batches about 790. In PIPs answered in both runs per hour of wall time: hidden2 at 12 + 6 about 420; 8 + 4 C4->R4 about 200, R4->R4 about 240. Small batches pay more for planning and share builds less, so batch size and build count are not separated here.
- Why C4->R4 PIPs got no answer: tiersample planned 12 builds each (8 probe + 4 control). In most cases Quartus honoured 7 of the 8 probe builds; one build routed otherwise. That is one build short, not a planning gap.
  - A: next 6 with fewer than 8 honoured, 1 no control; interior 2 with fewer than 4 controls, 1 both; rim 3 controls, 2 honoured, 2 both.
  - B: next 5 honoured; rim 6 honoured, 1 controls, 1 no control; interior 1 each.
  - Two PIPs had only 2-4 honoured and no control in their run.
  - A top-up pass of a few builds for PIPs one short would fix most of them.
