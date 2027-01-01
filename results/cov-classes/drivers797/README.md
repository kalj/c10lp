# drivers797: unknown bits of the code-less drivers of u (1 Jan 2027, records only; for the coverage plan)

Nothing from this goes into a table. Bit lists stay on benny.

## Inputs
- The 797 PIPs x->u, with no feature bits in our model, that the us602 records showed routed with u's far bits. By wire kind: LE_BUFFER->R4 570, R4->R4 102, C4->R4 97, C16->R4 14, R24->R4 14.
- All 18,928 builds of #56's 15 chunks. The corpus index was not used.

## Rule
- For each PIP x->u: bits in classsolve's window around u's anchor that are set in every build routing x->u.
- Kept only if no other routed PIP's feature bits in that build explain them (model bits).
- Background removed: bits set in more than 10% of the chunk's builds that don't route u.
- At least 4 uses in all.
- Then grouped by classsolve.key_of, comparing the bits at their relative place.
- "Hidden bit possible": a bit set in out/lo_quartus_0000.rbf (44,337 bits, which the index and records don't see) lies within 1 frame / 2 rows of the stable bits.

## Counts
- **Drivers:** 741 of the 797 have >= 4 uses; 310 of them have a stable, non-empty set of unknown bits (246 clean, 64 with a hidden bit possible).
- **Set size:** 4 bits for 250, 1 for 30, 2 for 9, 3 for 5, 5-7 for 16. 431 have no stable bit.
- **Classes of the 310:** 153 in all.
  - 72 seen at 1 position only.
  - 32 where 2 positions agree: 30 clean, 2 with a hidden bit possible.
  - 42 where 3 or more positions agree: 29 clean, 13 with a hidden bit possible.
  - 7 where positions disagree.
- **Gap PIPs on the die** (master 1895d23: 552,407) in the agreeing classes: 191 in the 2-agree classes, 248 in the 3+-agree classes.

## Control: 100 certified drivers of the same wire kinds, routed in the same builds, >= 4 uses (seed 79701)
Each one's own feature bits were hidden from the script.

| Result | Drivers |
|---|---|
| found exactly its feature bits | 27 |
| found its feature bits plus more bits | 33 |
| found nothing | 40 |
| found only a part | 0 |

- None of the 40 "nothing" cases has a feature bit in the hidden set. Their bits fall under the 10% background rule: a mux bit shared with other drivers of other wires is set in more than 10% of builds that don't route u.
- "Plus more" fits the 250 four-bit sets: x->u's two bits plus two bits of something routed with it every time.

## Reading
The method finds a certified driver's feature bits exactly in only about a quarter of cases. It misses shared mux bits, and it adds bits that always come with the driver. So it can point at candidates, but it doesn't yield feature bits on its own. The agreeing classes cover 439 gap PIPs (191 + 248), against 552,407 gap PIPs on the die.
