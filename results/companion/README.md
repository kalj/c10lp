# Companion scan (31 Dec, after ev1's false certificate rd270156)

**Question:** is any code cell of an entry hop really the cell of a switch that is present in every use of the hop?
- Onward: a switch out of its destination.
- Preceding: a switch into its source.
- Branch: another branch out of its source.

In rd270156 the cell (923,85,7) of C4_X17_Y1_I54 -> C4_X17_Y0_I27 belonged to the onward switch C4_X17_Y0_I27 -> R4_X14_Y1_I21, present in all 30 uses.

**Method** (`cscan.py`, verdicts `verdict2.py`):
- Companions = switches in ALL uses (halves A+B together).
- For each cell and companion, count the cell in builds with the companion but not the hop.
- **own:** clear in ≥ 10 such builds. A configuration cell of the companion would be set every time the companion is used.
- **companion's:** ≥ 10 such builds and set in all → out.
- **undecided:** otherwise → out, listed separately.
- A cell is own only against every companion. A hop is own if all its cells are, or "own by variation" if no switch is in all its uses.
- Also recorded per cell: builds with another source into the destination, with and without the companion.
- Inputs: the edge entry built at research/74-edge2 d30e2d9 with the rows 26–28 file as of d5063e0 (29,433 hops taken), over all 161,911 corpus builds. The M9K input entry v3 (2,297 "in", the 296 one-cell hops included): companions from the 17,248 M9K measurement builds; companion-alone counts from those builds plus the corpus.

**Results**

| Entry | Own by variation | Own | Undecided | Companion's |
|---|---|---|---|---|
| Edge entry (29,433) | 26,531 | 2,900 | 2 | 0 |
| M9K inputs (2,297) | 2,136 | 140 | 21 | 0 |

- Edge entry: entry hops only. The scan also held 1 control hop and 60 released controls (58 own by variation, 1 own, 1 without uses; the control hop is companion's).
- Edge entry cells: 5,069 own, 3 undecided, 1 companion's (the control).
- M9K inputs: 48 of the 60 released controls have no uses in the M9K builds.
- Undecided hops: `out_lists.json`.

**Controls**
- C4_X17_Y1_I54 -> C4_X17_Y0_I27: companion's. (923,85,7): 2,091/2,091 set with the onward switch alone, 0/3,665 with another source and no onward switch. (930,125,7): own.
- 60 released switches from bit-identical ev1 designs: 0 companion's. In the corpus 58 are "own by variation", 1 own, 1 without uses. So this control shows no false positives, but few of them had a companion to test.

**Time and memory:** corpus pass 95 s, 238 MB peak. M9K pass 1 s; corpus pass for the M9K companions 31 s, 160 MB peak.
