# edge-c4, row 1: drivers into and taps out of C4 wires starting in row 1 — benny, 31 Dec

The method and scripts are the same as ../rows15_20/README.md: codes on half A; class key with destination row and frame width; half-B sweep and dual; ownership after the class step; local-line and uncertified-PIP claims; half-B far search with all uses up to 1,000; "in" needs ≥ 10 half-B uses. New since rows 15/20: each hop carries **"model code"** and **"vs model"** (equal / differs / none) against the table export 20dfaa0. The rows 15/20 entry file was regenerated with these fields too.

**Measurement:** 9,294 hops with ≥ 10 half-A uses.

**Half-B check:**
- 7,591 tests: sweep 7,562 pass / 22 flag / 7 too few; dual 0 for 7,510.
- Controls: A 44/44, B 12/12.

**Rules:**
- Ownership after the class step: 3 codes reduced.
- **489 hops have a class-code cell in the code of an "in" C4 Y0 -> LI Y1 candidate:** out (row-1 C4 wires run past the row-1 lines).
- 238 hops have a cell an uncertified PIP claims. Of the claiming PIPs, 121 are contradicted, 7 supported and 6 have no evidence.

**Far search (half B):** 7,584 hops; 128 with far cells, 239 with near misses only.

## Entry (`entry_candidates.json.gz`)

| Hop kind | in | thin | out |
|---|---|---|---|
| R4 → C4 | 1,566 | 174 | 1,282 |
| C4 → C4 | 958 | 38 | 359 |
| R24 → C4 | 142 | 6 | 54 |
| LE_BUFFER → C4 | 112 | 18 | 456 |
| C16 → C4 | 82 | 2 | 15 |
| IO_DATAIN → C4 | 18 | 0 | 0 |
| C4 → LOCAL_INTERCONNECT | 2,708 | 95 | 1,032 |
| C4 → R4 (taps) | 633 | 49 | 1,715 |
| C4 → R24 | 5 | 0 | 20 |
| C4 → C16 | 2 | 0 | 11 |
| **total** | **6,226** | **382** | |

- **vs model, "in" hops:** 299 equal, 9 differ, 5,918 have no model code.
- 165 "in" hops have a half-B near miss.
- Kepler's one-cell question (#74 comment 8239173943, 1b) is open for these codes too: see ../onecell/.
