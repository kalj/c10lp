# Border-wire renaming on the 10CL016 (danielgusvt, 14sea/Cyclone_CRAM_Mapper#5, 29 Dec 23:09)

benny, 2026-12-30. Our corpus, our coordinates. The question: does his renaming make our border switches keyable and
predictable?

## How it was tested

1. **Renaming.** Border wires are renamed to their ordinary index and home LAB, per his rules:
   - C4 Y0 I(4k+q) -> I(12+k), home row by (x mod 4, q);
   - C4 Y1 I48-59 -> I12-23, home row 5;
   - R4 X0 I(68+4k+q) -> I(17+k), home X3 for q = 0 / 3 by y mod 4.
2. **Learning.** Driver codes come from ordinary certified switches (master table 6195d92), stored relative to the home
   LAB's anchor. They are keyed by source kind and index, offset to the home, destination kind and index, and the
   home's x mod 4 / y mod 4 (his period).
3. **Prediction.** Each border switch gets its predicted code (borders.py).
4. **Check.** The predicted codes are judged on all 161,911 corpus builds (judgefast: h/H every predicted bit set in
   every use; k/K bit set while the destination is undriven).

## Results (our bottom-edge table, see below)

| rule | switches | home in the LAB grid | predicted (learned code) | used in corpus | all predicted bits set in every use, k = 0 | used >= 3x and holds | certified now: prediction agrees |
|---|---|---|---|---|---|---|---|
| C4 Y0 | 19,462 | 16,772 | 12,377 | 12,355 | 11,671 | 10,308 | 20 / 20 |
| C4 Y0, not keyed (q per table) | 40 | – | – | – | – | – | – |
| C4 Y1 I48-59 | 6,856 | 6,068 | 4,347 | 4,342 | 4,108 | 3,654 | 4 / 4 |
| C4 Y1 I0-47 (I/O-driven, not renamed) | 82 | – | – | – | – | – | – |
| R4 X0 | 2,251 | 2,198 | 939 | 939 | 926 | 763 | – |
| R4 X0, other q (not keyed) | 5,702 | – | – | – | – | – | – |

- **Failures sit at the clock spines.**
  - C4 Y0: 615 of its 684 failures are in the spine columns X12 / X29.
  - C4 Y1: 233 of its 234 failures are there.
  - Our keys already treat a switch that straddles a spine as its own class; this test's period keying doesn't.
  - The other failures are 69 for C4 Y0 and 13 for R4 X0. The R4 X0 ones are rows at a plane's end, where the row
    space aliases the next plane's first bytes and the back-conversion picks the wrong one.
- **Keys:** 1,812 of the 8,711 learned keys carry more than one code across positions. On our die, x mod 4 / y mod 4 of
  the home alone doesn't fix every code (spine columns, special columns).
- **The 2,415 far "not measured" PIPs of the r3-303 probes:** 11 have a border destination (all C4 Y1 I48-59). All 11
  are predicted and hold. The rest are ordinary wires, untouched by the renaming.

## A rule that fails here as written: C4 Y0 home rows

His table holds on our die only for x mod 4 = 0. Fitted from the corpus (fit_bottom.py: every C4 Y0 switch predicted
with home rows 2-5 and judged), our die uses his rows with the columns reassigned. Our x mod 4 = 0 / 1 / 2 / 3 take
his rows for x mod 4 = 0 / 3 / 1 / 2:

| x mod 4 (ours) | home row 2 | home row 3 | home row 4 | not keyed | switches supporting it |
|---|---|---|---|---|---|
| 0 | q=1 | q=0 | q=3 | q=2 | 867 / 961 / 945 |
| 1 | q=3 | q=2 | q=1 | q=0 | 540 / 587 / 584 |
| 2 | q=0 | q=3 | q=2 | q=1 | 647 / 846 / 896 |
| 3 | q=2 | q=1 | q=0 | q=3 | 1,136 / 1,093 / 1,212 |

In each (x mod 4, q), one home row holds for every supporting switch, with 0 to 66 switches holding under no row.

With his table as written, C4 Y0 gives 3,176 of 3,813 used switches holding, all of them at x mod 4 = 0.

## Not tested: the block rules

Our die has the same kind of names around the LAB grid's hole: R4 X9 with I > 33 at rows 15-19, and C4 with I > 23 at
Y15 and Y20 over X0-X8. The rows differ from his (X3-8, Y12-16), so his block tables were not applied.

Local only: per-switch rows and predicted bits. This README and the scripts carry counts and rules only.
