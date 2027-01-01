# ram-cells: the RAM block's configuration cells from Quartus's files alone (Kepler's 1c, #106; 1 Jan 2027)

`cellcheck.py` (no decoder and no file of ours). For each of the 6 ready positions and both layouts, over every Quartus build of a dual-old RAM
there:
- Take the block's band cells, minus the contents array (all 256 x 36 cells): 11,854 cells per position.
- List the cells set in every build, and those set in none.
- Compare them with m9kblock's table for the layout: `config(layout, "BUF", "dual old")`, which is what `block_cells()` writes, with
  RAM_NAMED as the named cells.
- The layout comes from the design's declared size: 512 x 9 is stored 18 x 512; depth <= 256 or width > 9 is 36 x 256.

Builds: 9,309 .rbf files from Quartus.

| source | builds |
|---|---|
| ramp sdpold, sdpoldq (56-position runs + X13_Y11 top-up) | 1,800 + 360 + 3,020 |
| ramp sdpw36 (ram-wide part 2) and ramw (part 1, flips included) | 2,400 + 266 |
| ramp sdpn{W}x{D} (ram-narrow, ram-const's controls) | 300 + 12 |
| romval's quartus_*_forced.rbf: ram-val, ram-small-val | 537 + 590 |

Left out:
- 8x512 and 4x512, which have another layout.
- ram-const's tied-pin builds, which the filename pattern did not pick up.
- ram-narrow-val and ram-comb-val, whose files are gone (see ram-in, evidence table).

## Result: no exception at any position or layout

| position | 512x9: builds | set in every build | (i) | (ii) | (iii) | 36x256: builds | set in every build | (i) | (ii) | (iii) |
|---|---|---|---|---|---|---|---|---|---|---|
| X13_Y9 | 469 | 29 | 0 | 0 | 0 | 784 | 28 | 0 | 0 | 0 |
| X13_Y10 | 466 | 29 | 0 | 0 | 0 | 548 | 28 | 0 | 0 | 0 |
| X13_Y11 | 3,423 | 29 | 0 | 0 | 0 | 545 | 28 | 0 | 0 | 0 |
| X25_Y9 | 466 | 29 | 0 | 0 | 0 | 548 | 28 | 0 | 0 | 0 |
| X25_Y10 | 469 | 29 | 0 | 0 | 0 | 581 | 28 | 0 | 0 | 0 |
| X25_Y11 | 466 | 29 | 0 | 0 | 0 | 544 | 28 | 0 | 0 | 0 |

- (i) a cell set in every build that the table doesn't name; (ii) a cell the table sets that isn't set in every build; (iii) a cell the table
  requires clear (named, not set) that is set in some build.
- The cells set in every build are exactly the table's set cells: 29 for 512x9 and 28 for 36x256 (25 and 24 of them are also set in the
  empty design). No route cell is set in every build, so there was nothing to explain.
- **Control**: the same run with (-3, -10) taken out of the table (in the check's own copy of the sets; m9kblock unchanged) reports it under
  (i) at all 6 positions for 36x256, and nowhere for 512x9, where the cell is clear. See `cells_control.json`.

The cell lists of each group stay on benny (`rcells-run/*_cells_local.json`).
