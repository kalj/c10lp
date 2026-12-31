# Block extent check (#106, Kepler's strip_diff.py at checks/106 e9f2f0d)

- Self-test: PASS.
- Records (`mkrec.py`, kept on benny: decoded bits): one per (build, block).
  - All 17,248 measurement builds: the build's own block (used).
  - Plus 2 random other sites per build (unused): 34,496 blocks, all 56 sites.
- Band: all row positions the reader has (`_positions`: −65..4).
- Frames −40..−1 and 256..325 from F[x]. The reader names −16..−1; END = F + 285.
- Groups: layout / clock source (BUF = global clock, I0, I1). 21 groups.
- `--known` = `lib/m9kblock.py` NAMED from research/106-rom dd2f993 (40 cells).

| Frames | Fixed | Config (all blocks) | Mixed | Missed (overall and in all 21 groups) |
|---|---|---|---|---|
| −40..−12 | 3: (−14,−34), (−13,−34), (−13,−30) | (−13,−29) only: used 0.0, unused 1.0; the same in every group | 280 | none |
| −40..−1 | 25 | (−13,−29), (−2,−52), (−2,0); per group also the clock, width and x36 cells of the table | 316 | none |
| 256..325 | 22 | none | 670 | none |

**(−24,−34)** is not a "config" cell by the tool's 0.99 rule:
- Set in 1,670 of 1,797 global-clock builds; 0 of 15,451 other used builds; 0 of 34,496 unused blocks.
- Clear in all global-clock builds at X13_Y28 (0/32) and X25_Y1 (0/47).
- At other sites it is missing in a few builds, e.g. X25_Y11 21/25, X13_Y14 22/26.
- So it is part of the global clock's feed (its path varies), not a cell of the block's configuration.

**Mixed cells left of −16:**
- The largest rates in used blocks are about 0.28. Each is set at all 56 sites in used blocks and nearly never in unused ones.
- These are routes in the LAB column to the left; the tool lists them with rates.

## The global clock's way into the block (`clkidx.py`, `clkidx.json`)

**Method**
- For each global-clock (BUF) build: the index k of the block's own hop LAB_CLK_I{k} -> BLK_CLK_BUF_{site}_I{k}, from the route record.
- Compared with the set cells of frames −40..−12.

**Result:** one cell per index, **(−24, −29−k)**.

| Index | Cell | Set with this index | Other BUF indices | I0/I1 builds | Unused blocks |
|---|---|---|---|---|---|
| I0 | (−24,−29) | 33/33 | 0/1,764 | 0 | 0 |
| I1 | (−24,−30) | 4/4 | 0 | 0 | 0 |
| I2 | (−24,−31) | 30/30 | 0 | 0 | 0 |
| I3 | (−24,−32) | 3/3 | 0 | 0 | 0 |
| I4 | (−24,−33) | 57/57 | 0 | 0 | 0 |
| I5 | (−24,−34) | 1,670/1,670 | 0/127 | 0/15,451 | 0/34,496 |

**Where the index is not I5**
- X13_Y28 uses I4 (26) or I2 (6); X25_Y1 uses I2 (22) or I4 (25), from a LAB_CLK in another column. Neither site ever uses I5 in these builds.
- The 48 builds elsewhere without (−24,−34) all use another index (I0 33, I4 6, I1 4, I3 3, I2 2).
