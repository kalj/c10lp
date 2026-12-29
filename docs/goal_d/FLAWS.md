# Goal D: flaws found in the released table

Certified codes found wrong after they were on by default in goal D (the safety record, as goal C's in
`docs/GOAL_C.md`, "Flaws found after the release"). Each entry: what was wrong, how long it was certified, how it was
found, what had and hadn't caught it, and how it is contained.

| Found | Flaw | Certified since | Used in a validated design? | How found / what missed it | Contained |
|---|---|---|---|---|---|
| 2026-12-28 | `C4_X37_Y17_N0_I5->R4_X38_Y17_N0_I16` (#78's entry, class `C4\|5\|-1\|0\|R4\|16\|x6y1`): the code lacks a far cell, (1869, 1121) absolute, set in all 6 honoured Quartus builds routing the hop and in neither control | 2026-12-26 (#78 default-on) | No (0 designs in the existence validation) | #102: the three-way corpus check over every entered switch (r3-278) left it undecided; its Quartus probe (r3-279, `tiersample --cells`) measured the missing cell. #78's own gate (corpus check with the old union rule, far-span probes per (key, class)) did not catch it: the union rule removed cells set in any control, and the far-span probe of its class was taken at another position | Held (`out/assoc_hold.json`, `_held_r3276`), with the class's unvalidated siblings; validated siblings at X21 don't need the cell (position-specific: the east edge) |
| 2026-12-28 | `LE_BUFFER_X5_Y10_N0_I22->LOCAL_INTERCONNECT_X4_Y10_N0_I11` (#71's entry, class `LE_BUFFER\|22\|1\|0\|LOCAL_INTERCONNECT\|11\|x4y2`): the code lacks a far cell, (231, 677) absolute, set in all 6 honoured builds and in neither control | 2026-12-23 (#71 on by default in goal D) | No | as above (r3-278 / r3-279); #71's gate at the time (corpus check, union rule) did not catch it | Held, with the class's unvalidated siblings; validated siblings at X21 don't need the cell (position-specific: X4 / X5) |
| 2026-12-28 | `LE_BUFFER_X6_Y1_N0_I16->R4_X6_Y1_N0_I10` (#71 / #78 entry): the code lacks a far cell, set in every honoured build (4 of 8) and in no control | from its entry until Karl's hold of 2026-12-28 (#102) | No | #102: one of the 4,795 entered switches the corpus check couldn't judge (held by Karl's decision); its far-span probe at its own position (r3-283 chunk 05, results/r3-283/) measured the missing cell. The entry's gate at the time (corpus check with the union rule, one far-span probe per (key, class) at another position) didn't catch it. Position: **bottom row Y1, one of #95's island LABs**, again an edge | Held (`out/assoc_hold.json`, `_held_r3276`) |
| 2026-12-29 | `R4_X1_Y1_N0_I23->LOCAL_INTERCONNECT_X1_Y1_N0_I32`: the code lacks a far cell, (173, 68) / (174, 68), set in every honoured build and in no control | until the hold of 2026-12-29 | No | r3-289 (benny): far-span probe at its own position of r3-281's class-carried switches without position-level evidence (Karl's option (a), probe first). Position: corner X1Y1 | Held (`_held_r3276`, results/local-289/hold_batch_0229.json) |
| 2026-12-29 | `LE_BUFFER_X1_Y28_N0_I6->R4_X2_Y28_N0_I1`: the code lacks a far cell, (73, 1933) | until the hold of 2026-12-29 | No | r3-289 (benny), as above. Position: corner X1Y28 | Held |
| 2026-12-29 | `LE_BUFFER_X1_Y1_N0_I14->R4_X2_Y1_N0_I5`: the code lacks a far cell, (68, 44) / (69, 45) / (170, 42) | until the hold of 2026-12-29 | No | r3-289 (benny), as above. Position: corner X1Y1 | Held |
| 2026-12-29 | `R4_X34_Y20_N0_I14->R4_X37_Y20_N0_I15`: the code lacks a far cell, (1705, 1389) | until the hold of 2026-12-29 | No | r3-289 (zen's chunk 03, results/local-289/). Position: R4 ending at X37, the right edge-near columns | Held |
| 2026-12-29 | `LE_BUFFER_X3_Y1_N0_I19->R4_X4_Y1_N0_I14`: the code lacks a far cell, (140, 75), (142, 75) | until the hold of 2026-12-29 morning | No | r3-289z (far-span probe at its own position; results/local-289/batch_0629.json) | Held |
| 2026-12-29 | `R4_X2_Y11_N0_I15->R4_X5_Y11_N0_I14`: the code lacks a far cell, (70, 767), (73, 767) | until the hold of 2026-12-29 morning | No | r3-289z (far-span probe at its own position; results/local-289/batch_0629.json) | Held |
| 2026-12-29 | `LE_BUFFER_X8_Y2_N0_I17->R4_X5_Y2_N0_I25`: the code lacks a far cell, (312, 146), (314, 147) | until the hold of 2026-12-29 morning | No | r3-289z (far-span probe at its own position; results/local-289/batch_0629.json) | Held |
| 2026-12-29 | `LE_BUFFER_X2_Y4_N0_I17->R4_X3_Y4_N0_I10`: the code lacks a far cell, (134, 241), (136, 241) | until the hold of 2026-12-29 morning | No | r3-289 zen 06-07 (far-span probe at its own position; results/local-289/batch_0629.json) | Held |
| 2026-12-29 | `R4_X7_Y1_N0_I31->R4_X3_Y1_N0_I30`: the code lacks a far cell, (416, 51) | until the hold of 2026-12-29 morning | No | r3-289 zen 06-07 (far-span probe at its own position; results/local-289/batch_0629.json) | Held |
| 2026-12-29 | `LE_BUFFER_X2_Y4_N0_I17->R4_X3_Y4_N0_I7`: the code lacks a far cell, (134, 280), (136, 280) | until the hold of 2026-12-29 morning | No | r3-289 zen 06-07 (far-span probe at its own position; results/local-289/batch_0629.json) | Held |

**The entries' honest figure after the re-check:** 3 faulty codes found in the 42,421 switches #71 and #78 entered
(r3-278 / r3-279 / r3-283, 28 Dec). All three were at edge positions, where #46, #60, #72 and #74 also sat; the re-check of every
class-carried certified switch at the edges and around the hole (r3-281) is done (#102).

**The rate where it was measured** (Kepler, 2026-12-28): among the held switches without position-level evidence, 1 faulty code in about 3,700 probes measured (r3-283's 1,945 and zen's four chunks' ~1,760); quote that figure, not the earlier estimate from 2 in 298. All three flaws sit at edge positions (X37 / X38, X4 / X5, Y1).

**r3-289 (29 Dec):** 4 more "code lacks a far cell" in about 4,700 measured switches of r3-281's unevidenced group (benny's 3,066 + zen's chunks 01-04): 3 at the X1 corners, 1 at X37. Again edges.

**After r3-289 / r3-289z (29 Dec, morning):** 13 flaws in all, every one at the die's rim (X1-X5, X36-X40, Y1-Y4, Y28 corners). Kepler on #102: rim rule proposed; the rim sample (r3-292) measures the class-carried codes there.
