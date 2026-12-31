# Why ev1-ev3 tries failed, per box (Tycho 31 Dec)

Every placement try of every ev1, ev2 and ev3 design (strictval records' `tried` / `causes`), counted per box. Names and counts only.
Uncertified designs: 14 (ev1 rd270298, ev1 rd270307, ev2 rd280360, ev2 rd280369, ev2 rd280378, ev2 rd280441, ev2 rd280459, ev2 rd280819, ev2 rd280828, ev2 rd280837, ev2 rd280927, ev2 rd281008, ev2 rd281087, ev3 rd300587). A design that fails in one box is tried in the next (up to 3), so a certified design can contribute failed tries too.

**How "no output-path start" is known:** strictval's cause for those tries is the generic "FAILED: nextpnr place / route, assemble". Only the last try's nextpnr log is kept.
The split is by the box: if no output-path start of out/iopaths.json lies inside it, the output LE gets an empty region and nextpnr fails (benny, 30 Dec: rd280360's logs; fixed by master fb7da67). Every such try is in a box with no start, and no generic nextpnr failure occurred in a box with starts.

| Box | Output starts | Certified | no output-path start in the box (nextpnr fails, inferred) | placement (no legal placement) | nextpnr place/route failed, box has starts | timeout | refused by the independent check |
|---|---|---|---|---|---|---|---|
| 1,1,8,4 | 11 | 128 |  |  |  | 4 |  |
| 1,1,8,5 | 14 | 10 |  |  |  |  |  |
| 9,1,16,4 | 17 | 134 |  | 1 |  |  |  |
| 9,1,16,5 | 22 | 10 |  |  |  |  |  |
| 17,1,24,4 | 5 | 135 |  |  |  |  |  |
| 25,1,32,4 | 2 | 128 |  | 3 |  |  |  |
| 33,1,40,4 | 1 | 135 |  |  |  |  |  |
| 1,13,8,16 | 11 | 154 |  | 44 |  |  |  |
| 9,13,16,16 | 14 | 96 |  |  |  | 1 | 1 |
| 17,13,24,16 | 3 | 68 |  |  |  |  |  |
| 25,13,32,16 | 0 | 0 | 67 |  |  |  |  |
| 33,13,40,16 | 0 | 0 | 133 |  |  |  |  |
| 9,17,16,20 | 5 | 200 |  |  |  | 2 |  |
| 17,17,24,20 | 3 | 69 |  |  |  |  |  |
| 25,17,32,20 | 0 | 0 | 68 |  |  |  |  |
| 33,17,40,20 | 0 | 0 | 133 |  |  |  |  |
| 9,21,16,24 | 2 | 213 |  |  |  |  |  |
| 17,21,24,24 | 2 | 207 |  | 3 |  |  |  |
| 1,25,8,28 | 1 | 145 |  | 3 |  |  |  |
| 9,25,16,28 | 1 | 71 |  | 6 |  |  |  |
| 17,25,24,28 | 2 | 75 |  | 3 |  |  |  |
| 25,25,32,28 | 1 | 77 |  |  |  |  |  |
| 33,25,40,28 | 0 | 0 | 74 |  |  |  |  |
| **total** | | **2055** | **475** | **63** | **0** | **7** | **1** |

**Last try's kept nextpnr log** (the uncertified designs' last box): 14× placement (no legal placement): "Unable to find legal placement for cell 'X' of type 'LUT4"

**Where reasons concentrate:**
- No output start: all 475 such tries are in the 5 boxes without a start (X25-40 rows 13-20, 33,25,40,28). None of those boxes ever certified a design. ev4 (0aa0f1a, with fb7da67) covers them.
- Placement: 44 of 63 are in 1,13,8,16: 44 of its 198 tries failed (22%), as first (13), second (19) and third (12) box alike. So it's the box, not a last-resort effect. Elsewhere at most 6 per box (≤ 8%): row 1-4, 17,21 and the row 25-28 boxes.
- Timeouts (7): 1,1,8,4 (4), 9,17,16,20 (2), 9,13,16,16 (1). Decoder refusal: 1 (rd280399 in 9,13,16,16, a zero_own cell set by a routed switch; see ../zero_own/).
