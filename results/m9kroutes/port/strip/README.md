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
