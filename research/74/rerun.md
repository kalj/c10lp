# #74: the far-cell flaws re-probed (2026-12-29 evening). H4' / H5 have no support.

## Rerun
Three tiersample runs at 4e382ac (default tables), `--farspan 4 --hops <the 21 of FLAWS.md> --keys 21 --pack 5`:
seed 1301077 with `--builds 6`, seeds 1302077 and 1303077 with `--builds 12`. 146 builds in all, kept on benny
(c10lp-own77/out/flaws21*_builds). Far sets are pooled per flaw.

How to read the output below:
- "old" is the original record: honoured builds / controls, and the far cells set in all honoured builds and in no control.
- "new" counts builds with ALL those cells set (out of honoured builds), and controls with any of them set (out of controls).

```
C4_X0_Y2_N0_I8->LOCAL_INTERCONNECT_X1_Y3_N0_I32 | r3-292: 6/2, cells [(68, 44), (69, 45)] | all cells 15/30 (any 15), controls 4/6
C4_X0_Y4_N0_I5->LOCAL_INTERCONNECT_X1_Y5_N0_I30 | r3-292: 5/2, cells [(67, 173), (69, 172)] | all cells 19/30 (any 19), controls 4/6
C4_X37_Y17_N0_I5->R4_X38_Y17_N0_I16 | no old far-set record | new honoured 30, controls 6
LE_BUFFER_X15_Y28_N0_I0->R4_X16_Y28_N0_I2 | no old far-set record | new honoured 28, controls 3
LE_BUFFER_X1_Y1_N0_I14->R4_X2_Y1_N0_I5 | r3-289: 6/2, cells [(68, 44), (69, 45), (170, 42)] | all cells 13/27 (any 14), controls 2/6
LE_BUFFER_X1_Y27_N0_I17->C4_X1_Y23_N0_I18 | r3-292: 6/2, cells [(105, 1647), (108, 1646)] | all cells 12/30 (any 12), controls 2/6
LE_BUFFER_X1_Y28_N0_I6->R4_X2_Y28_N0_I1 | r3-289: 6/2, cells [(73, 1933)] | all cells 6/28 (any 6), controls 1/4
LE_BUFFER_X2_Y4_N0_I17->R4_X3_Y4_N0_I10 | local-289: 6/2, cells [(134, 241), (136, 241)] | all cells 14/29 (any 14), controls 3/4
LE_BUFFER_X2_Y4_N0_I17->R4_X3_Y4_N0_I7 | local-289: 6/2, cells [(134, 280), (136, 280)] | all cells 18/30 (any 18), controls 3/4
LE_BUFFER_X3_Y1_N0_I19->R4_X4_Y1_N0_I14 | r3-289z: 6/2, cells [(140, 75), (142, 75)] | all cells 14/27 (any 14), controls 4/6
LE_BUFFER_X5_Y10_N0_I22->LOCAL_INTERCONNECT_X4_Y10_N0_I11 | no old far-set record | new honoured 0, controls 0
LE_BUFFER_X6_Y1_N0_I16->R4_X6_Y1_N0_I10 | r3-283: 4/2, cells [(137, 78)] | all cells 9/29 (any 9), controls 3/5
LE_BUFFER_X8_Y2_N0_I17->R4_X5_Y2_N0_I25 | r3-289z: 6/2, cells [(312, 146), (314, 147)] | all cells 15/29 (any 15), controls 3/6
R4_X1_Y1_N0_I23->LOCAL_INTERCONNECT_X1_Y1_N0_I32 | r3-289: 5/2, cells [(173, 68), (174, 68)] | all cells 9/23 (any 9), controls 1/2
R4_X2_Y11_N0_I15->R4_X5_Y11_N0_I14 | r3-289z: 6/2, cells [(70, 767), (73, 767)] | all cells 21/30 (any 21), controls 3/6
R4_X2_Y1_N0_I23->LOCAL_INTERCONNECT_X3_Y1_N0_I20 | r3-292: 6/2, cells [(210, 75), (212, 75)] | all cells 17/30 (any 17), controls 2/5
R4_X2_Y1_N0_I6->LOCAL_INTERCONNECT_X3_Y1_N0_I21 | r3-292: 6/2, cells [(68, 44), (69, 45)] | all cells 14/26 (any 15), controls 4/5
R4_X2_Y2_N0_I30->C4_X1_Y3_N0_I10 | r3-292: 6/2, cells [(208, 162), (209, 162)] | all cells 20/30 (any 20), controls 2/6
R4_X30_Y28_N0_I7->LOCAL_INTERCONNECT_X31_Y28_N0_I33 | r3-292: 5/2, cells [(1599, 1975), (1602, 1974)] | all cells 1/28 (any 1), controls 1/5
R4_X34_Y20_N0_I14->R4_X37_Y20_N0_I15 | local-289: 6/2, cells [(1705, 1389)] | all cells 7/30 (any 7), controls 1/6
R4_X7_Y1_N0_I31->R4_X3_Y1_N0_I30 | local-289: 6/2, cells [(416, 51)] | all cells 19/29 (any 19), controls 6/6
```

In all 18 flaws with an old record, the old far cells are set in only part of the builds that use the hop
(1/28 to 21/30), and in controls too (16 of 18).

## Expected number of chance verdicts in the old runs
Far-span records on the results branch (any entry with a far verdict, seeded controls left out):

| run | far entries | measured (>= 2 controls) | "code lacks a far cell" |
|---|---|---|---|
| r3-283 | 2,124 | 1,947 | 3 |
| r3-284 | 2,416 | 2,184 | 7 |
| r3-285 | 383 | 354 | 0 |
| r3-288 | 2,437 | 2,099 | 9 |
| r3-289 | 3,770 | 3,090 | 14 |
| r3-289z | 962 | 755 | 4 |
| local-289 | 2,764 | 2,182 | 9 |
| r3-291 | 1,470 | 1,246 | 4 |
| r3-292 | 9,692 | 8,155 | 22 |
| **all** | **26,018** | **22,012** | **72 (0.33%)** |

Honoured builds among the measured: 6 in 16,706; 4–5 in 1,867; 7–12 in 3,439. Every verdict came from a single run;
FLAWS.md records no repeat.

**The chance rate per switch.** For each of the 20 sampled flaw switches, I resampled 6 builds and 2 controls from
its pooled 146-build data and asked whether any far cell is set in all 6 and in neither control. 2,000 draws per switch.
- Mean P = **0.007** per switch (range 0 to 0.036).
- Over ~22,000 measured switches, that predicts **~150 chance verdicts**. The old runs found 72.
- The rate is measured on rim and corner switches, where routes are dense, so it likely overstates the interior rate.
  Even so, the 72 verdicts (and the 21 flaws drawn from them) are fully within what chance produces. No excess is left
  for a mechanism to explain.

## Consequence for #74
The Kepler success test asked for a mechanism that predicts the 21 flaws from position. These results remove the
thing to predict.
- **H4' (an extra hidden segment at the rim): no support.** The cells are not specific to the hop.
- **H5 (a probe artefact): supported in a general form.** The artefact is statistical, multiple comparisons at
  n = 6 / 2 controls, rather than the source-driver mechanism I first proposed.
- Falsifier for this conclusion: if a far verdict is real, it must recur at n >= 12 in a fresh seed with the cell
  absent from the controls. 0 of 18 did.
- What would change the conclusion: a far cell set in >= 90% of honoured builds and in no control, over >= 24 builds,
  for any of the 21.

## For the probe rule
A far-cell verdict needs a confirming rerun with a fresh seed, or a stricter test (e.g. >= 12 honoured builds and the
cell's control rate estimated from >= 6 controls), before it is entered as a flaw. Changes to FLAWS.md, the rim
rule, the double-probe-pass requirement and the holds are the coordinator's, after Kepler's review.
