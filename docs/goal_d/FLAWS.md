# Goal D: flaws found in the released table

Certified codes found wrong after they were on by default in goal D (the safety record, as goal C's in
`docs/GOAL_C.md`, "Flaws found after the release"). Each entry: what was wrong, how long it was certified, how it was
found, what had and hadn't caught it, and how it is contained.

| Found | Flaw | Certified since | Used in a validated design? | How found / what missed it | Contained |
|---|---|---|---|---|---|
| 2026-12-28 | `C4_X37_Y17_N0_I5->R4_X38_Y17_N0_I16` (#78's entry, class `C4\|5\|-1\|0\|R4\|16\|x6y1`): the code lacks a far cell, (1869, 1121) absolute, set in all 6 honoured Quartus builds routing the hop and in neither control | 2026-12-26 (#78 default-on) | No (0 designs in the existence validation) | #102: the three-way corpus check over every entered switch (r3-278) left it undecided; its Quartus probe (r3-279, `tiersample --cells`) measured the missing cell. #78's own gate (corpus check with the old union rule, far-span probes per (key, class)) did not catch it: the union rule removed cells set in any control, and the far-span probe of its class was taken at another position | Held (`out/assoc_hold.json`, `_held_r3276`), with the class's unvalidated siblings; validated siblings at X21 don't need the cell (position-specific: the east edge) |
| 2026-12-28 | `LE_BUFFER_X5_Y10_N0_I22->LOCAL_INTERCONNECT_X4_Y10_N0_I11` (#71's entry, class `LE_BUFFER\|22\|1\|0\|LOCAL_INTERCONNECT\|11\|x4y2`): the code lacks a far cell, (231, 677) absolute, set in all 6 honoured builds and in neither control | 2026-12-23 (#71 on by default in goal D) | No | as above (r3-278 / r3-279); #71's gate at the time (corpus check, union rule) did not catch it | Held, with the class's unvalidated siblings; validated siblings at X21 don't need the cell (position-specific: X4 / X5) |
| 2026-12-28 | `LE_BUFFER_X6_Y1_N0_I16->R4_X6_Y1_N0_I10` (#71 / #78 entry): the code lacks a far cell, set in every honoured build (4 of 8) and in no control | from its entry until Karl's hold of 2026-12-28 (#102) | No | #102: one of the 4,795 entered switches the corpus check couldn't judge (held by Karl's decision); its far-span probe at its own position (r3-283 chunk 05, results/r3-283/) measured the missing cell. The entry's gate at the time (corpus check with the union rule, one far-span probe per (key, class) at another position) didn't catch it. Position: **bottom row Y1, one of #95's island LABs**, again an edge | Held (`out/assoc_hold.json`, `_held_r3276`) |

**The entries' honest figure after the re-check:** 3 faulty codes found in the 42,421 switches #71 and #78 entered
(r3-278 / r3-279 / r3-283, 28 Dec). All three were at edge positions, where #46, #60, #72 and #74 also sat; the re-check of every
class-carried certified switch at the edges and around the hole (r3-281) is done (#102).

**The rate where it was measured** (Kepler, 2026-12-28): among the held switches without position-level evidence, 1 faulty code in about 3,700 probes measured (r3-283's 1,945 and zen's four chunks' ~1,760); quote that figure, not the earlier estimate from 2 in 298. All three flaws sit at edge positions (X37 / X38, X4 / X5, Y1).
