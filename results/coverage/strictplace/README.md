# strictplace outside X4–9 × Y8–14: is a per-box connectivity table worth it? (Tycho 31 Dec)
`out/labconn.json` in every checkout here is the default box [4, 8, 9, 14]. For any other box, `nextpnr/strictplace.py` exits ("box … outside the connectivity table's box") and nextpnr places alone.

**Test:**
- Checkout c10lp-ev2r (04ac351 with ev2 b1's tables). Box 17,13,24,16 only (SV_GRID=8,4 SV_GRID_X=17,24 SV_GRID_Y=13,13).
- 50 designs, seeds 290000–290049, ev2's settings (C10LP_STRICTPLACE=1 SV_MAXREG=60 --regions 1).
- A: the default table. B: `labconn.py 17,13,24,16` (12 s, 1.4 GB).
- A/B ran while the source check loaded the machine; A2/B2 repeated them on a quiet machine.

| Arm | Certified | Bit-identical | Seconds per design, median / mean |
|---|---|---|---|
| A (default) | 50 | 50 | 38 / 48 (loaded) |
| B (table for the box) | 50 | 50 | 16 / 25 (loaded) |
| A2 (default) | 50 | 50 | 24 / 33 |
| B2 (table for the box) | 50 | 50 | 17 / 26 |

- Every design's routed switches are the same set in A2 and in B2 (50 of 50).
- B2 was faster for every design: about 7 s, roughly 30%.

**Verdict:** no gain in what is certified, and no change in routes, for designs of this size (SV_MAXREG=60) in this box. The only gain is time. Not a clear case for making it general.
