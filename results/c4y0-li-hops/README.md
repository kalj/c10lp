# C4 Y0 -> LOCAL_INTERCONNECT Y1 hop codes (#84 coverage, measurement only; benny, 2026-12-30)

These hops have no code in the table. Every C4 Y0 border probe continues into a local line by one, and the #74 next-hop
test showed their cells are the far flags. The codes here are measured from probe builds already made; no new builds.
**No table proposal until Kepler has checked them.**

**Builds.** 38,881 route records with their .rbf:
- border probes (c10lp-bprobe, c10lp-bprobe2);
- C4 Y0 replication and next-hop test (c10lp-brepl, research/74-ctl8 6c98331).

2,767 C4_X*_Y0 -> LOCAL_INTERCONNECT_X*_Y1 hops are used; 2,497 of them in ≥ 10 builds (`index.log`).

**Method** (`lihop.py`, as mapping/m9kcodes.py):
- Code of a hop = the window cells set in every build that uses it, minus those set in any of up to 300 builds where the
  destination line is undriven (from a fixed pool of 600 builds), with the baseline removed.
- Window: frames from the nearest LAB column left of the destination column to the end of the nearest one right of it;
  plane-unrolled rows 0..373 (the I/O-row band through row 4).
- Then `m9kown.py` (research/106 186edc4) against the export_bits table at master 20dfaa0: it removes cells that a
  certified PIP into a different destination owns. It changed no code with ≥ 10 uses (10 hops with fewer uses lost a cell).

**A first run with a narrower window** (LAB columns x-1..x+1 only) left 127 codes with ≥ 10 uses empty. All were in
columns 14, 19, 26 and 35, on lines I15–I37: their cells lie in the frames of the non-LAB column to the left (13, 18, 25,
34). The final window fills 202 such codes; the other 2,537 came out identical.

**Controls** (both pass):
- A: 72 fake hops, each made of builds where the destination is undriven and left out of its undriven set. All 72 came
  out empty.
- B: 66 hops checked against the most-used other source into the same line (non-empty codes). All 66 differ.

**Code sizes** (`lihop_codes_own.json.gz`, cells [frame, byte, bit]):

| Uses | 0 | 1 | 2 | 3 | 4 | 5+ |
|---|---|---|---|---|---|---|
| ≥ 10 | 3 | 998 | 1,490 | 5 | 0 | 1 |
| 3–9 | 21 | 80 | 124 | 15 | 1 | 1 |
| 1–2 | 3 | 2 | 4 | 3 | 2 | 14 |

The 3 empty codes with ≥ 10 uses come from C4_X0_Y0 (the left edge) into LOCAL_INTERCONNECT_X1_Y1 I26 / I33 / I35.

**Agreement with the next-hop test:** the code of each tested switch's usual next hop equals its flagged cells for 39 of
the 40 switches. For C4_X40_Y0_N0_I25->LOCAL_INTERCONNECT_X40_Y1_N0_I2 the flagged cell is one of the code's 2 cells.

**Consistency per site** (`consist.py`, `lihop_consist.json`):
- Relative code = cells relative to the destination LAB column's first frame.
- Kind = (source I, destination I, dx) plus the destination column mod M.
- The codes repeat with the **destination column mod 8**. With mod 1, 2 and 4, 391–527 sites per keying come out
  "other": the same kind takes one of two codes on alternating 4-column groups (e.g. 7, 15, 23, 39 vs 11, 19, 27).

| Keyed by | Sites (≥ 10 uses) | Equal | Superset | Subset | Other |
|---|---|---|---|---|---|
| (kind) | 2,492 | 1,881 | 27 | 57 | 527 |
| (kind, x mod 4) | 2,492 | 2,039 | 30 | 32 | 391 |
| (kind, x mod 8) | 2,489 | 2,477 | 11 | 1 | 0 |

The 12 non-equal sites at mod 8 are mostly at the edges: X1–X5 (8), X19, X27, X30, X38.

Local only: the builds and the per-build bits stay on benny. These files hold codes, counts and node names.
