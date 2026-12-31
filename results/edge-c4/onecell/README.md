# One-cell codes: selection or a lost second cell? (Kepler #74 comment 8239173943, 1b) — benny, 31 Dec

**Question:** 72% of the new R4 → C4 codes and 62% of the new C4 → C4 codes at rows 15/20 have one cell, against a few percent where the model had a code. Is that selection, or a second cell the measurement removed because it is set in some build with the destination undriven?

**Scan** (`onecell.py`), per one-cell class code (R4/C4 → C4; row 0, rows 15/20, row 1), on half A (the measurement half):
- AND over up to 200 uses of the raw bits beyond the baseline in the hop's window: all frames from the left LAB column to the end of the right one, **all bytes**, **no undriven subtraction**.
- Each surviving cell: its rate in 300 half-A builds with the destination undriven.
- A **lost-cell candidate** is set in 100% of uses and in 1–60% of undriven builds. It "repeats across the class" if the same relative cell is a candidate at ≥ 2 sites of the class key.

## Results (`summary.json`, `onecell_*.json.gz`)

| | row 0 | rows 15/20 | row 1 |
|---|---|---|---|
| one-cell codes | 2,821 | 4,047 | 1,207 |
| nothing else set in every use | **2,480 (88%)** | **3,903 (96%)** | **1,114 (92%)** |
| a cell at 1–60% undriven | 128 | 80 | 35 |
| … of which it repeats across the class | 70 | 66 | 19 |
| extra cells only < 1% undriven | 134 | 44 | 25 |
| extra cells only at 0 undriven | 79 | 20 | 33 |

- **No cell anywhere is set in 100% of uses with more than 60% of undriven builds.**
- At row 0, the cells at 0 undriven are: removed by ownership at measurement (63), owned by a certified PIP elsewhere (32, e.g. the hop into the source wire or an LI hop), or outside the measured row band (62).

**One-cell share of "in" codes, by whether the model already has a code:**

| | no model code | model has a code |
|---|---|---|
| rows 15/20, R4 → C4 | 2,217 / 3,059 (72%) | 230 / 3,192 (7%) |
| rows 15/20, C4 → C4 | 1,207 / 1,940 (62%) | 58 / 2,788 (2%) |
| row 1, R4 → C4 | 758 / 1,565 | 1 / 1 |
| row 1, C4 → C4 | 271 / 956 | 0 / 2 |

## Reading

**Mostly selection.** For 88–96% of the one-cell codes, no other cell in the window is set in every use, at any undriven rate. So the undriven subtraction did not remove a second cell; there was none to remove. These positions have one-cell codes, and the model has no code for most of them. A second cell outside the window would have been a far cell; hops with far cells are already out.

The candidates (128 / 80 / 35 hops, 155 repeating across their class) are listed per hop under "lost-cell candidates" and "repeating across the class". They are the cases to look at, e.g. with a contrast.

**Entry rule (Tycho, 31 Dec):** a one-cell hop is taken into the entry only if this scan finds nothing in "set in every use". Hops with any other cell set in every use, at any undriven rate, are left out: 422 in the combined entry of rows 0, 1, 15 and 20. That closes the 1–60% gap without a further control. The 155 that repeat across their class wait.

**Control:** a certified two-cell code (table 20dfaa0) with one cell hidden; the scan must list the hidden cell at 100% of uses.
- Row 0: 20/20. Rows 15/20: 20/20. Row 1: **3/3** (only 3 certified two-cell codes have ≥ 10 half-A uses in row 1's index).
- **Limitation:** every hidden cell had 0 undriven hits. The control shows the scan finds a missing cell; it does not exercise the 1–60% band.
