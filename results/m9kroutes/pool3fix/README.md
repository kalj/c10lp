# pool3 count fix: rerun of the ROM entry's pooled test (v3), 31 Dec

**The bug** (#106): in pool3.py two third-cell counts add numpy uint8 values: `ownB[h][rc] += bit(...)` and `RA[...][rc] += bit(...)`.
- With numpy 2.2, int += uint8 stays uint8, so these counts wrap at 256, and a count of 256 reads 0.
- A wrapped 0 can wrongly list a third cell, and a listed third cell puts the hop OUT, whatever the retest says. So the bug can only put hops out, never in.
- und / oth / cnt / cntA count `+= 1` and were not affected.

**The fix:** `int(bit(...))` in those two places (`pool3fix.diff`, 2 lines). Same inputs as v3 (25,872 builds), both directions. Only the two counts changed.

**Report only.** entry106_codes.json / _keys.json and every other table are unchanged. Adding switches to the released entry is a table change: it needs Kepler's check and Karl's decision.

## What changes

| | third-cell outs v3 -> fixed | verdicts changed | -> in | -> thin | -> other out |
|---|---|---|---|---|---|
| in_entry (into the M9K) | 443 -> 388 | 55 | **2** | 47 | 6 (5 codes differ between sites, 1 held claim) |
| out_entry (out of the M9K) | 1,071 -> 1,009 | 62 | **24** | 10 | 28 (27 surviving cells, 1 held claim) |

- Every change is from "out: third cell" to another verdict. No other verdict moved.
- Besides these, 59 (in) and 547 (out) hops changed only in their holdout or retest fields, not in their verdict.
- **New ins, input direction:**
  - C4_X13_Y2 I13 -> LI_X13_Y3 I42
  - R4_X11_Y2 I9 -> LI_X13_Y2 I9
- **New ins, output direction (24):**
  - X13: Y9 1, Y17 1.
  - X25: Y2 1, Y4 2, Y6 1, Y8 2, Y10 1, Y12 1, Y14 1, Y16 2, Y18 1, Y20 2, Y22 1, Y24 3, Y26 1, Y28 3.
- **X13_Y16 gets no new way in**, in either direction.
- Per-hop list with the old and the fixed verdict: `changes.json` (switch names only).
