# The 16 left-going R4->R4 classes of gapx: floorplan and anchor rules (2 Jan ~17:25; exploratory, no builds)

HYPOTHESIS ONLY: the answers had been seen when these rules were tried, so nothing here counts until new positions confirm it (Tycho). Not adopted.

- Floorplan (basegen.labs()): 36 LAB columns; the interior columns without a LAB anchor (block columns) are X13, X18, X25, X34.
- All 16 disagreeing classes are left-going (v.x < u.x) with a block column between the wires' columns, or at the source wire's column, at some position. Their learning positions have u at X10/X18/X26 or X19/X27 (v 4 or 3 columns left). At the distance-105 positions (e.g. R4_X18_Y5 -> R4_X15_Y5) the source wire is in block column X18 and drive_lab (v.x + 3 = 18) lands on that block column. At the distance-363 positions (e.g. R4_X26 -> R4_X23) block column X25 lies between v and v.x + 3.
- Anchor rules tried on all left-going classes (r4left2.txt; "agree" = every answered position of the class has the same relative bits):

| anchor column for left-going R4->R4 | the 16 | the 15 that agree under drive_lab |
|---|---|---|
| v.x + 3 (drive_lab, the current rule) | 0 | 15 |
| v.x + 4 | 16 | 15 |
| v.x + 5 | 16 | 15 |
| v.x + 0, + 1, + 2 | 0 | 0 |
| the 3rd / 4th / 5th LAB column after v (block columns skipped) | 4 | 0 |
| u's column | 3 | 15 |

- Candidate hypothesis: left-going R4->R4 PIPs are anchored at column v.x + 4 (equally v.x + 5; these positions can't tell the two apart), which makes all 31 left-going classes agree. Under drive_lab the 15 agree only because no block column lies in (v.x, v.x + 5] at their positions (so +3, +4 and +5 all give a constant shift there).
- Test it with new positions: left-going R4->R4 PIPs with the source wire in a block column (X13, X18, X25, X34) or a block column between v.x and v.x + 5, predicted under v.x + 4 and under v.x + 5 before building, including positions that tell +4 from +5 (a block column at v.x + 5).
