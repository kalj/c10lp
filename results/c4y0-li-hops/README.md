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

## Sweep + dual on the main corpus (entry candidate; #84, benny 30 Dec 23:05–23:20; no table touched)

`corpus/corpus_check.py` runs over the 161,911 corpus builds (c10lp/out/fuzz_corpus) for the 2,497 hops with ≥ 10 uses.
Each hop gets its **class code**: the majority code of its (source I, destination I, dx, destination column mod 8),
placed at the hop's column.
- 2,482 hops: the class code is the hop's own code.
- 12: own code differs from the class code.
- 3: own code empty.

**Held out: all of it.** None of the 38,881 probe builds the codes were measured from is in the corpus (by build name),
so the held-out sweep equals the full one.

| | pass | flag | too few (< 3 uses) |
|---|---|---|---|
| sweep (every code cell set in every use) | **2,480** | 2 | 15 |

| dual: max k/K over builds where the destination is undriven | 0 | (0, 0.1%] | > 0.1% |
|---|---|---|---|
| hops (all with K ≥ 10; no code cell set in the baseline) | 2,495 | 2 | **0** |

- **The 2 flags are one class**, I3 → I23, dx 1, column mod 8 = 3: C4_X2_Y0_N0_I3->LOCAL_INTERCONNECT_X3_Y1_N0_I23 and
  C4_X26_Y0_N0_I3->LOCAL_INTERCONNECT_X27_Y1_N0_I23.
  - The class code has 3 cells: (x, 52, 7), (x+1, 52, 7), (x+2, 235, 7). The 3-cell code is set in full in 0 of 11 corpus
    uses (X3) and 10 of 50 (X27).
  - The third cell is the extra one: X27's own measured code is the 2 cells (1488, 52, 7), (1489, 52, 7).
  - These 2 dual results above 0 are the same two hops, on the third cell (k = 110 and 115 of ~160k).
  - So this class's majority code carries an extra cell; it is one of the 6 codes with 3+ cells.
- **Too few: 15 hops**, mostly at the edges (X2, X3, X5, X6, X8, X9, X17, X20, X27, X37, X40); the corpus rarely routes them.
- **Controls:** (a) 40/40 seeded sweep codes (one cell moved one frame) flagged; (b) 12/12 seeded dual codes (one cell moved
  onto a non-baseline cell set in ≥ 50% of a 2,000-build sample) above 1%.
  - First run (`first_run.log`): 38/40 and 0/0. Two moves landed on another cell of the same code, and the
    always-set cell search was too narrow. Both fixed; the real-hop results are identical in the two runs.

## Two-site class rule and the entry candidates (benny, 30 Dec 23:30–23:45)

**Two-site class rule** (Kepler, #74 comment 8236410784), in `corpus_check2.py`: a class with fewer than 3 sites has no
majority. With 2 sites and 2 different codes it takes the smaller code if it is a subset of the other; otherwise the
class gets no class code ("two sites").
- Class sizes: 92 hops are in two-site classes, 5 in one-site classes.
- Over all classes it changes exactly 2 codes, the I3 → I23 class (dx 1, x mod 8 = 3): X3 and X27 now have the 2 cells
  (x, 52, 7), (x+1, 52, 7). No two-site class is left without a code.
- Re-run on the corpus (`corpus2/`): sweep 2,482 pass / 0 flag / 15 too few; dual 2,497 at 0; controls 40/40 and 12/12.
  - X3: 11 of 11 uses have both cells set; X27: 50 of 50. Both duals are 0.

**`entry_candidates.json.gz`**, written by `entry.py`. Per hop (all 2,767): the final class code (absolute cells), sites
in the class, corpus uses, sweep and dual verdicts, and "in" or the first reason it is out.

| Verdict | Hops |
|---|---|
| **in** | **2,449** |
| out: in Kepler's findings (checks/74 a3e21da) | 34 |
| out: fewer than 10 probe uses (code not tested) | 270 |
| out: fewer than 3 corpus uses | 14 |
| out: sweep flag | 0 |
| out: dual k > 0 | 0 |

- **Kepler's findings:** 36 distinct hops in 43 entries (24 uncertified-PIP cell, 7 other-line cell, 12 shape; some
  hops are in 2–3 sections). The 2 hops of the I3 → I23 class are settled by comment 8236410784 and counted on their
  verdicts. Both are in.
- **"Fewer than 3 corpus uses"** is 14, not 15: one of the 15 too-few hops is also in Kepler's list.
