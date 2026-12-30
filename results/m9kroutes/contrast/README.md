# m9k-contrast (#106): oversized input codes. Step 1, offline (benny, 2026-12-30 ~23:00–23:12)

The 17,248 measurement builds only (`index.pkl`, as `../input_diag/`). The m9k-holdout builds are not used, so they stay
held out for the input side. Script `contrast1.py`; output `step1.json.gz`.

**(a) Row-1 destinations re-measured with the I/O-row band in the window** (563 hops with ≥ 3 uses). The rule is
m9kcodes_in.py's, then m9kown.py's subtraction. One difference: once same-site builds run out, the undriven set is filled
from the same block column only, because the index holds each build's own column. For hops with ≥ 10 uses:

| old → new | new size 1 | 2 | 3 | 4+ |
|---|---|---|---|---|
| was empty (217) | 77 | 125 | 14 | 1 |
| same | 8 | 15 | | |
| superset of the old code | | 1 | 1 | 4 |
| changed | 1 | | | 2 |

**(b) Layout/port cells removed from control-input codes with 3+ cells.** A cell is removed only if it is set in ≥ 90% of
the same-site builds of the uses' layouts where another source drives the control input (≥ 5 such builds). That removed
201 cells from 180 codes, each listed in `step1.json.gz` with its rate, build count and layouts. Sizes after: 144
two-cell, 7 one-cell, 29 still 3+.

**(c) Rule 2 and the remaining codes**
- 225 oversized codes contain their class's 2-cell code (kind, column, y mod 4).
- **239 remain with 3+ cells:** 124 control-input, 76 R4 → local line, 39 C4 → local line, at 171 destinations (58
  control inputs, 113 local lines).

| Destinations | distinct sources already seen at the site: 1 | 2 | 3–4 | 5+ |
|---|---|---|---|---|
| control input (58) | | | | 58 |
| local line (113) | 22 | 25 | 16 | 50 |

**What the remaining control-input codes need** (`source_elsewhere.json`): every remaining control-input destination already
has ≥ 5 other sources. But for 114 of the 124 hops, the **source local line is never driven without the hop** in these
builds. Its own mux cells, those of the hops into it, therefore come with every use:
- 101 of the 124 contain cells of measured hops into their source line.
- Removing all of those cells would empty 15 codes and leave 21 with 1 cell. The contamination likely runs both ways:
  the hops into the line also carry the control-input cells, the "next hop" companions in `../input_diag/`.

So for control inputs the missing contrast is **the source line driven to a different destination**, not more sources
into the control input. For the 115 local-line codes, the source is used elsewhere in 97 cases (≥ 1 build) but 47
destinations have only 1–2 sources: there the missing contrast is **other sources into the destination**.
