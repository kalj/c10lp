# edge-c4, rows 26, 27 and 28: drivers into and taps out of C4 wires starting in rows 26–28 (benny, 31 Dec)

**Method:** the same steps and scripts as rows 15/20 (see `../rows15_20/README.md`), with `EDGE_ROWS=26,27,28 EDGE_TAG=r26_28`. Codes come from half A (columns X1..X41).

**Half-B check** (`check_summary.json`)
- 20,569 hops with ≥ 10 half-A uses; 18,539 tested (class code placed).
- Sweep: 18,515 pass, 11 flag, 13 too few.
- Dual: 0 for 17,971 tests; (0, 0.1%] 82; (0.1%, 1%] 471; (1%, 10%] 15.
- Controls: A 44/44 flagged, B 12/12 > 1%.
- Ownership after the class step: 2 class codes reduced. Local-line overlaps: 0.
- Class codes with a cell an uncertified PIP claims: 167.

**Uncertified-PIP claims** (`uncertified_claims.json.gz`): 167 hops, 66 PIPs.

| Outcome | Claims | Notes |
|---|---|---|
| contradicted | 165 | |
| no evidence | 27 | |
| supported | 3 | those hops are out |

**Far cells on half B** (`farB.json.gz`): 18,526 hops; 714 with far cells, 2,189 with near misses only, 15,623 clean.

## Entry (`entry_candidates.json.gz`)

| Hop kind | in | thin | out |
|---|---|---|---|
| R4 → C4 | 5,188 | 287 | 2,538 |
| C4 → LOCAL_INTERCONNECT | 4,971 | 28 | 233 |
| LE_BUFFER → C4 | 2,719 | 28 | 1,326 |
| C4 → C4 | 1,518 | 85 | 592 |
| C4 → R4 | 1,229 | 86 | 2,894 |
| R24 → C4 | 528 | 10 | 65 |
| C16 → C4 | 260 | 8 | 41 |
| C4 → R24 | 8 | 0 | 16 |
| C4 → C16 | 0 | 0 | 6 |
| **Total** | **16,421** | **532** | |

- Of the R4 → C4 out: 2,280 have fewer than 10 half-A uses (code not tested).
- 1,851 of the "in" hops have near misses (listed).

**One-cell codes** (`../onecell/onecell_r26_28.json.gz`):
- 2,109 one-cell R4/C4 → C4 codes; 5,217 two-cell codes.
- Lost cell repeats across the class: R4 123, C4 22. Candidate at one site only: 73 + 23. No candidate: 1,611 + 257.
- Control 20/20.
- The entry rule of `../onecell/README.md` applies.

## Mux-block rule (31 Dec, after ev1's false certificate rd270156; `../muxrule.py`)

**Rule (Tycho):**
- All inputs of an R4 / C4 / local-line mux sit together.
- Each code cell must lie within 4 frames and 2 plane-aware rows of a cell of another input into the same destination. The other inputs come from this entry, entry74 and the released table.
- A hop with fewer than 2 other inputs can't be judged and is out.

**Check against entry74:** exactly 1 cell outside its block: C4_X17_Y1_I54 -> C4_X17_Y0_I27 at (923,85,7), rd270156's cell. 710 hops have fewer than 2 other inputs.

**Effect here** (`entry_candidates.json.gz` now carries the rule):

| Hop kind | Reason | Taken out |
|---|---|---|
| C4 → LI | fewer than 2 other inputs | 24 |
| C4 → R4 | fewer than 2 other inputs | 56 |
| LE_BUFFER → C4 | fewer than 2 other inputs | 2 |
| LE_BUFFER → C4 | cell outside its mux block | 1 |

Result: **16,341 in, 529 thin** (was 16,421 / 532).
