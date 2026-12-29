# #74 notes (local, benny) — 2026-12-29

## H1: wire cut short at the edge (Tycho's 26 Dec rule: span off the LAB grid / in the hole)
Applied to the 21 flaws (flawpos.py): only 5 of 21 have a cut-short dst or src wire
(C4_X37->R4_X38 span to X41; R4_X34 span through X34; two C4_X0 sources; LE_X15_Y28->R4_X16 span through X18).
16 of 21 are on full-length wires whose drivers sit on LABs. H1 does NOT predict the flaws. Rejected as the main mechanism.

## Observation: the missing far cells sit in R4 driver bands of a neighbouring column
farcells.txt: every located far cell is at frame offset ±13..±19 of some LAB column (the R4 driver bands:
left-going +13..+15, right-going -19..-17, r4r4model / corner.py), but not the band the class code uses:
- R4_X2_Y11 -> R4_X5_Y11_I14: cells X1-16, X1-13 (X1 = the SOURCE wire's driver column)
- LE_X8_Y2 -> R4_X5_Y2_I25 (left-going, driver X8 band +13..+15): cells X7+16 / X8-17 (X8's other-direction band)
- LE_X3_Y1 -> R4_X4_Y1_I14: X3-16, X3-14
- LE_X1_Y1 -> R4_X2_Y1_I5: X1-18, X1-17, X3+14
- LE_X2_Y4 -> R4_X3_Y4_I10 / I7: X2+13, X2+15
- R4_X7_Y1 -> R4_X3_Y1_I30: X10+15
- R4_X34_Y20 -> R4_X37_Y20: X33-15
- R4_X1_Y1 -> LI_X1_Y1: X3+17 / X4-17
- LE_X1_Y28 -> R4_X2_Y28: X1-13
Rows: mostly 17..52 rows below the LAB's N0 anchor; Y1 cases at rows 42-51 (below Y1's anchor 94).
Next: compare each far cell with the class code's own cells (shift by one column = 35 frames? other direction band?),
and with the same switch class mid-die (do mid-die instances set anything at that offset?).

## Code vs far cell (codecmp.py / codecmp.txt, tables from c10lp-r3-297/out at c8652be, read-only)
- Class codes found for the flaw keys (measured_classsolve_accepted, entry56/78 keys). Example R4|23|0|0|LI|32 at X1Y1:
  code [[-16,-20],[-14,-20]] rel. to X1Y1 (the select's own LAB); far cells at +87/+88 frames, -26 rows = X4's
  right-going driver band (X4-18/-17). X4 = sx+3 = the driver column of R4_X1_I23 (left-going). So the far cell
  looks like a cell in the SOURCE wire's driver mux, not a shifted copy of the code.
- Same pattern in R4_X2_Y11->R4_X5 (far cells in X1 = R4_X2's driver column), LE_X8_Y2->R4_X5_I25 (X8 = driver column).
- 10 of 21 FLAWS rows give no far-cell coordinates in the text: need the probe records (results branch r3-289/292 batch files).
Working hypothesis H2: at the rim, Quartus sets an extra cell in the driver mux of a wire whose driver column sits at the
die edge (X1-4 / X37-40 / Y1-row muxes), a cell mid-die instances of the class never need. To test: (a) far cells for
all 21 from the probe records; (b) for each, is the cell in the driver band of the source or target wire's driver LAB?
(c) falsifier: among the 7,879 rim codes r3-292 CONFIRMED, H2's predicate must be mostly false.

## Far cells for 20 of 21 (farsets.py from results/ probe records + FLAWS text; farloc.txt)
Cells set in every honoured build and in no control, as (column frame offset, row offset):
- 18 of 20 lie in a driver band: frame offset -19..-13 or +13..+17 of some column (R4 right-going -19..-17,
  left-going +13..+15, C4 cx+1 band -16..-13). Exceptions: LE_X5_Y10->LI_X4_Y10 (X5+5, the LE band) and
  C4_X37->R4_X38 (X38-16, borderline in band).
- Most come as a PAIR (f, f+1..3 at the same row): the shape of one driver mux setting (corner.py: "a driver is a pair").
- The SAME pair X1-18/-17 at Y1-50/-49 (abs (68,44),(69,45)) is the far set of 3 different flaws
  (LE_X1_Y1->R4_X2_Y1_I5, R4_X2_Y1_I6->LI_X3_Y1, C4_X0_Y2->LI_X1_Y3). So the far cell belongs to a shared driver at the
  corner, not to the switch.
H4 (working): at the rim, some named switches are realised by Quartus with one more driver setting (a second wire's
driver pair near the edge, a hidden extra segment). The class code, learned mid-die where no such segment exists, lacks it.
For a position-only predictor: decode each pair to the wire it drives (r4drv_model.json / c4drv.json), then state which
(switch class, position) needs which extra segment. Falsifier: the predictor must flag 0 of r3-292's 7,879 confirmed
rim codes and r3-296..299's identical-build-validated rim switches.

## Decoding the far pairs by frame band (driver models: c4drv.py C4 driver = frames 19..22 of column cx or -16..-13 of
## cx+1; r4drv_right.py right-going R4 driver = frames +16/+18 of the source LAB; r4drv_model left-going = +13/+14)
Absolute frames re-based on the column whose band they fit (X0 = the left I/O column, base 86-35 = 51 by extension):
| flaw | far pair (abs) | band | reading |
|---|---|---|---|
| LE_X3_Y1->R4_X4_Y1_I14 | (140,75),(142,75) | X2 +19/+21 | C4 driver, column X2 |
| R4_X2_Y1_I23->LI_X3_Y1 | (210,75),(212,75) | X4 +19/+21 | C4 driver, column X4 (same row 75 as above) |
| R4_X2_Y11->R4_X5_Y11 | (70,767),(73,767) | X0 +19/+22 | C4 driver in the I/O column X0 |
| LE_X1_Y28->R4_X2_Y28 | (73,1933) | X0 +22 | C4 driver band, X0 |
| R4_X30_Y28->LI_X31_Y28 | (1599,1975),(1602,1974) | X30 -16/-13 | C4 driver, column X29 (cx+1 band) |
| LE_X1_Y27->C4_X1_Y23 | (105,1647),(108,1646) | X2 -16/-13 | C4 driver, column X1 (cx+1 band) |
| R4_X34_Y20->R4_X37_Y20 | (1705,1389) | X33 -15 | C4 driver band, column X32 |
| C4_X37_Y17->R4_X38_Y17 | (1869,1121) | X38 -16 | C4 driver band, column X37 |
| C4_X0_Y4->LI_X1_Y5 | (67,173),(69,172) | X0 +16/+18 | right-going R4 driver from X0 (R4 starting X1) |
| LE_X8_Y2->R4_X5_Y2_I25 | (312,146),(314,147) | X7 +16/+18 | right-going R4 driver from X7 |
| LE_X6_Y1->R4_X6_Y1_I10 | (137,78) | X2 +16 | right-going R4 driver band, X2 |
| LE_X1_Y1->R4_X2_Y1_I5, R4_X2_Y1_I6->LI_X3_Y1, C4_X0_Y2->LI_X1_Y3 | (68,44),(69,45) | X0 +17/+18 | ? (not a known band shape) |
| R4_X1_Y1_I23->LI_X1_Y1 | (173,68),(174,68) | X3 +17/+18 | ? same shape |
| R4_X2_Y2_I30->C4_X1_Y3 | (208,162),(209,162) | X4 +17/+18 | ? same shape |
| LE_X2_Y4->R4_X3_Y4 (I10, I7) | (134,241/280),(136,..) | X2 +13/+15 | left-going R4 driver band, X2 |
| R4_X7_Y1_I31->R4_X3_Y1_I30 | (416,51) | X10 +15 | left-going R4 band, X10 |
| LE_X5_Y10->LI_X4_Y10 | (231,677) | X5 +5 | LE band (exception) |
Reading: the extra cells are almost all ANOTHER WIRE'S DRIVER SETTING: a C4 driver (8), an R4 driver (7), or a
pair of a new shape (+17/+18, 5 flaws, all Y1-Y2 near X0-X4). H4': at the rim, Quartus drives one extra wire along with
the named switch (a hidden second segment). Next: identify that wire per flaw (row -> track via c4drv / r4drv tables) and
check whether it is the continuation of the named wire past the die edge.

## Reverse lookup of the far cells in the strict switch table (reverse.py / reverse.txt)
No far set is exactly the code of any switch in strict_switches_goald.json (so the hidden setting isn't a known PIP).
One clear case: C4_X37_Y17_I5->R4_X38_Y17's far cell (1869,1121) is in the code of ALL 5 drivers of the SOURCE wire
C4_X37_Y17_I5 (R4_X36_Y16_I23, R4_X37_Y16_I23, LE_X37_Y16_I14, LE_X38_Y16_I11/I13 -> C4_X37_Y17_I5): a cell
shared by the source wire's driver mux.
H5 (alternative, to rule out before H4'): some flaws are a probe artefact. The honoured builds all drive the source
wire U; if the controls don't (or drive it through another mux group), U's driver cells appear "set in every honoured
build and in no control" and get read as a missing far bit of U->V. To check: what the controls route
(tiersample's control choice), and whether the far cells of the 12 wire-sourced flaws are U-driver cells. H5 can't
explain the 8 LE_BUFFER-sourced flaws (an LE buffer has no driver mux), so it is at most a partial explanation.

## The controls drive the same source u (tiersample: "the same source u to other targets v2"), so a cell of u's
## own driver should appear in the controls too: H5 is weak unless the path INTO u differs between builds and controls.

## Far cell vs the flaw's own code (shift.py / shift.txt; anchors per switchmodel, rough for LE drivers)
Frame distance far - code, in columns (35 frames each):
- about one R4 span (3-4 columns) along the row: R4_X2_Y11->R4_X5 (-4), LE_X8_Y2->R4_X5_I25 (-4), R4_X7_Y1->R4_X3 (+4),
  R4_X34_Y20->R4_X37 (-3.6), R4_X1_Y1_I23->LI_X1 (+3), R4_X2_Y2->C4_X1_Y3 (+3), LE_X1_Y1->R4_X2_Y1 (+3, third cell)
- 2 columns: R4_X2_Y1_I6->LI_X3 (-2), R4_X2_Y1_I23->LI_X3 (+2)
- 1 column: R4_X30_Y28->LI_X31_Y28 (exactly the code's shape moved -35 frames, +18 rows), LE_X2_Y4->R4_X3 (+1)
- 0 columns (vertical): C4 sources/targets (C4_X0_Y2, C4_X0_Y4, LE_X1_Y27->C4_X1_Y23): far cells in the same frames,
  rows apart (about one C4 span).
Reading: the far cell tends to sit ONE WIRE SPAN AWAY from the code, i.e. at the other end of the long wire in the
switch: the "far span" the probe reads. For R4_X7_Y1_I31 (left-going, span X7..X10, driver X10) the far cell X10+15
is in the left-going driver band of X10, i.e. the far end of u holds u's own driver.
Open: whether these far-end cells are (a) u's driver at the far end, set because at the rim u can be reached only
one way (then H5 with a fixed upstream path), or (b) a far-end connection of the wire at the edge.
Test for (a): the honoured builds' routes into u (need the tiersample build routes; not in the records).
