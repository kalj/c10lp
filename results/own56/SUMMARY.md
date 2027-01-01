# #56 full run: summary (1 Jan 2027)

All 15 chunks ran on benny (worktree c10lp-own56, research/56 entry with C10LP_ENTRY56=1, routed-file planner). Settings: `--builds 10 --controls 4 --pack 5 --farspan 4`, plus the #60 control switch in every chunk. Per-chunk records (counts and verdicts only) are in `run/`. The totals are in `summary.json`.

## Result
- **6,744 switches measured, 0 contradicted**: no "code cell not set", and no far verdict saying that the code lacks a cell. There are also 0 "possible extra cell".

| Verdict | Switches |
|---|---|
| confirmed | 6,733 |
| far side undecided | 8 |
| far side not measured | 3 |

- The #60 control gave its expected verdict in all 15 chunks: "code cell not set", with a far cell that is set in every honoured build and in no control.
- Far side of the confirmed switches:
  - 6,131 are "far cells not with the hop (refuted)".
  - 602 are "far cell set with the hop and in every control (u's, not the hop's)".
- The 8 undecided switches have a far cell that is set in every honoured build and in some controls, but not all. The 3 not measured have fewer than 2 usable controls. All 11 are listed in `summary.json` ("odd"), with chunk, group, honoured builds and controls.
- Honoured builds per switch:

| Honoured builds | Switches |
|---|---|
| 10 | 5,648 |
| 9 | 960 |
| 8 | 119 |
| 7 | 11 |
| 6 | 4 |
| 5 | 2 |

## By group
Groups come from groups.py: hole, then rim by lib/rim.at_rim, then next to an M9K or multiplier column, then interior.

| Group | Confirmed | Undecided | Not measured | Total |
|---|---|---|---|---|
| interior | 3,674 | 3 | 1 | 3,678 |
| next | 2,193 | 2 | 0 | 2,195 |
| rim | 779 | 2 | 2 | 783 |
| hole | 87 | 1 | 0 | 88 |

By Tycho's rim cut (either end at X1-2, X4-5, X37-40, Y1 or Y28):

| Position | Confirmed | Undecided | Not measured |
|---|---|---|---|
| in the cut | 946 | 2 | 2 |
| inside | 5,787 | 6 | 1 |

## Cost
- 18,928 builds in total, 1,235 to 1,288 per chunk.
- 46 to 76 min per chunk, with 3 chunks at once. The main process peaked at 6 GB per chunk.
- chunk15 was stopped once by the memory guard (19:36, next to a class-reader run) and rerun from the start with the same seed.
