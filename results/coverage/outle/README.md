# Output LE with no candidate in the region (X ≥ 25, rows 13–20)

**Symptom:** in ev1 and ev2, no design was certified in the boxes 25,13,32,16, 33,13,40,16, 25,17,32,20 and 33,17,40,20. In ev2 b1 that was 168 of 168 attempts, all "FAILED: nextpnr place / route". The same columns certify in rows 1–4.

**Cause:** `nextpnr/c10lp_netlist.py`, `--out-le auto`.
- The output LUT (the LUT whose register drives Q) may only sit on output-path starts of `out/iopaths.json` (paths to D5 at X6Y0) inside the region, certified ones first.
- The library has 0 starts in those four boxes. So `cand` is empty, the regions file gives the output LUT `[]`, and nextpnr asserts `DeterministicRNG::rng: n > 0` on every seed. In rd280360 the LUT is le6.
- Starts per box, all / certified:

| Box | Starts | Certified |
|---|---|---|
| 1,1,8,4 | 14 | 5 |
| 9,1,16,4 | 24 | 13 |
| 17,1,24,4 | 5 | 0 |
| 25,1,32,4 | 2 | 0 |
| 33,1,40,4 | 1 | 0 |
| 1,13,8,16 | 16 | 5 |
| 9,13,16,16 | 17 | 3 |
| 17,13,24,16 | 3 | 0 |
| 9,17,16,20 | 6 | 3 |
| 17,17,24,20 | 4 | 1 |
| **25,13 / 33,13 / 25,17 / 33,17** | **0** | **0** |

**Fix** (`outle_fix.diff`, applies to 04ac351): if no start lies inside the region, use the starts nearest to it (certified ones first; Manhattan distance in LABs to the box) and say so. It acts only when `cand` is empty.

**Test** (reproduction checkout at 04ac351 with ev2 b1's tables 892518caa47250fc; the ev2 checkout untouched; patch reverted afterwards):
- rd280360 without the fix: `nofix_*.txt`.
- With the fix, in 25,13,32,16 and in 33,17,40,20: routed with seed 1, certified, decode complete, decompiled netlist proven equivalent (`fix_*.txt`).
- Quartus cross-check of the 33,17,40,20 build (`ycheck_*.log`): honoured 186/186, identical except the RCF-mode bit.

**Also found:** `out/labconn.json` in every checkout here is the default box [4, 8, 9, 14] (`mapping/labconn.py` with no box). So `nextpnr/strictplace.py` exits ("box … outside the connectivity table's box") for every region outside X4–9 × Y8–14, and C10LP_STRICTPLACE=1 has effectively been off there. A measurement of whether that matters follows.
