# M9K input side: why 594 codes stay oversized and 217 come out empty (#106; benny, 2026-12-30 23:00–23:30)

Analysis of the input codes with ≥ 10 uses after the ownership subtraction (`m9k_codes_in_own.json.gz`). It uses the
17,248 existing builds only, at light CPU. `index.py` gives each build its block column (the block column plus the LAB
columns either side, all rows, baseline removed); the other scripts test one hypothesis each. Local: the builds and
per-build bits stay on benny. These files hold hop names, cell positions, counts and rates.

## Empty codes (217): the code is in the I/O-row band, outside the window

- **H5 holds for all 217.** Every empty code goes into a block-column local line in **row 1**
  (LOCAL_INTERCONNECT_X13_Y1 / X25_Y1). Each has cells that are set in every use and never in a same-site build where the
  destination is undriven. All of those cells lie in the **I/O-row band**: plane-unrolled positions below row 1's start.
  The window's rows y ± 3 leave that band out, because lutpos has no row 0 (`empty.py`).
- Code sizes with the band included: 72 one-cell, 125 two-cell, 17 with 3 cells, 1 with 9. 22 of them also have cells
  far away (rows +5 … +27).
- H6 (the code cells are also set where the destination is undriven, so the subtraction removed them) and H7 (a zero
  code) are refuted: every one of the 217 has such a clean cell.
- It's the same gap as the C4 Y0 → LOCAL_INTERCONNECT Y1 codes (`results/c4y0-li-hops/`): their cells sit at
  unrolled 30–86.
- **Rule:** for row-1 destinations, the window must include the I/O-row band (unrolled 0 to row 1's start).

## Oversized codes (594): mostly contamination of a regular 2-cell code

| Hypothesis | Test | Result |
|---|---|---|
| H1-prev: cells of the hop into the source | cell set where the source is driven but this hop is not used (≥ 90%, ≥ 5 builds) | **refuted as a general cause:** 0 of the 594 codes; 3 cells among all 2-cell codes |
| H1 general: cells of a companion hop (in ≥ 95% of the uses) | cell set where the companion is used and this hop is not (≥ 90%) | explains 172 cells: 103 with LE_BUFFER → R4 (the R4 source's driver in these designs), 53 with the next hop into a control input, 16 other |
| H2: cell of an uncertified PIP into another destination | table export at 20dfaa0 | 22 codes, 1 cell each |
| H3: block configuration that comes with the layout or port | cell set in same-layout builds where another source drives the destination (≥ 90%) | 164 control-input codes have 1–2 such cells; removing them leaves 126 two-cell codes |
| H4: some destination lines have 3-cell codes | lines where every code is 3+ | **refuted:** 0 lines; the 68 lines with an oversized code also have 1- and 2-cell codes |
| H8: the oversized code contains its class's 2-cell code (kind, column, y mod 4, from other sites) | subset test | **217 of the 241 testable** (27 C4, 98 control input, 92 R4); 24 don't; 353 have no 2-cell code of their class elsewhere (243 of them control inputs) |

- **After H1 + H3** (`companion.py`): 170 codes come out with 2 cells, 339 keep 3+ and 25 drop below 2.
- **Low contrast is the common factor:**
  - The oversized R4 / C4 codes have few builds where another source drives the same destination: median 30 and 8,
    against 69 and 77 for the 2-cell codes of the same kinds.
  - They also have fewer uses: median 16 and 12.5, against 19 and 16.
  - With few contrasting builds, "set in every use, clear where undriven" keeps whatever else the uses share.
- **Rule, as far as these builds show:**
  1. Where the class (kind, column, y mod 4) has a 2-cell code at another site, take it: 217 codes contain it. It still
     needs a held-out sweep and dual, as the output side gets.
  2. Remove layout/port cells (H3) for control inputs.
  3. What's missing for the other 353, mostly control inputs with no 2-cell class reference: contrast builds, i.e.
     builds at the same site where the destination is driven by other sources. That takes targeted builds, not more of
     the same draws.

## Files
- `attrib2.json.gz`: every input code with ≥ 10 uses. Per cell: rates where the source is driven (prev), where another
  source drives the destination (other), and in same-layout builds (layout).
- `companion.json.gz`: per oversized code, its companion hops, each cell's best companion and rate, and the residual.
- `empty.json.gz`: per empty code, the cells set in every use, their rate where the destination is undriven, and
  whether they lie in the window.
- `attrib.py` (first pass: source / shared / mixed cells, next-hop dependence), `attrib2.py`, `companion.py`,
  `empty.py`, `index.py`, `logs.txt`.
