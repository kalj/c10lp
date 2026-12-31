# UART boxes b2 / b6 / b7: what blocks routing ("no net named")

**Setup:**
- The original UART (registers starting at 1) on research/100-bench 0610aab, in the three boxes that end with "router gave up / no seed routes and nextpnr names no net".
- nextpnr-bench is run through a `--debug` wrapper (`debug-wrapper.sh`) that keeps every run's log: 192 logs (b2 72, b6 96, b7 24).
- `critnets.py` takes each critical-path net of every router2 run and compares:
  - its LAB distance;
  - the wires nextpnr used;
  - the shortest path in the certified switch set (`out/strict_switches_goald.json`), from the source's LE buffer to any local line of the sink's LAB.

**One line per box:**

| Box | Blocking nets (critical path, ≥ 2 ns) | Cause |
|---|---|---|
| b2 26,1,33,3 (rows Y1-3) | n98, n78 (seed 1); n88, n85 (2); n100, n81, n94 (3); n22, n21 (4): 7 of 9 between neighbouring LABs, median 29 wires where 2 certified hops exist | timing, not routability: router2 routes every net (overuse 0) in all 4 seeds, at 47-65 MHz against the flow's 100 MHz target |
| b6 10,14,17,19 (next to the hole) | n100, n111 (seed 1); n113, n183 (2); n80, n78, n103 (3); n104, n80, n78 (4): 6 of 10 between neighbouring LABs, median 17.5 wires where 2 certified hops exist | the same: overuse 0 in all 4 seeds, 44-82 MHz |
| b7 1,24,8,28 (top-left corner) | n18, n65 (seed 1); n18 (2); n18, n66 (3); n86, n84, n83 (4): median 17 wires, certified shortest median 5 | the same: overuse 0 in all 4 seeds, 61-86 MHz |

**What happens in each box:**
- Router1 stops at its 600-arc cap.
- Router2 then resolves all overuse (overused = 0 at the end of every run), but the timing check fails: "Max frequency for clock 'n2': 44-86 MHz (FAIL at 100.00 MHz)".
- nextpnr names no net because no net is unroutable.

**Why the nets are slow:**
- In every seed, 83-94% of the critical path's routing delay is in a few nets that take 8-34 wires (2.4-10.4 ns) between LABs 1-2 apart.
- Short certified paths exist for them (median 2 hops in b2 / b6, 5 in b7). So the router detours around wires other nets hold. It is not a hard gap.
- The detours come from a thinner certified graph in these boxes:

| Box | Certified exits per LE buffer (mean) | LE buffers with no certified exit |
|---|---|---|
| b1 (certifies) | 5.60 | 2% |
| b5 (certifies) | 5.50 | 1% |
| b8 (certifies) | 5.03 | 10% |
| b2 | 4.03 (C4 exits 1.25 per buffer in the bottom rows) | 7% |
| b6 | 4.43 (beside the hole) | 14% |
| b7 | 4.65 (the corner) | 11% |

- With fewer short ways out, nets compete for them, and the losers detour.

**Cause, in short:** missing certified switches (P1-P3 in `../../edge-exits/`) turn into congestion, and the congestion turns into timing. No net is missing a certified path outright.

**What would change it:**
- More certified switches in these areas.
- A lower timing target for these runs. Every seed here reaches at least 44 MHz; that is the flow's decision, not a certification one.
