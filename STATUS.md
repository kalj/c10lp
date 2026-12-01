# Status

Updated 2026-12-01 06:58. History and reasoning: RESEARCH_LOG.md.

## Summary

**Goal:** small Verilog designs → Yosys → nextpnr → our assembler → a working bitstream for the 10CL016 (Arduino MKR
Vidor 4000), without Quartus. **About 97% there.**

- **Works today:** `make design V=FILE TOP=MODULE` turns a Verilog file into a bitstream: LUT logic, registers with
  enable / async / sync clear, inputs D1..D4, output D5, and one ROM (`$readmemh`, up to 512 × 4). Eleven designs run
  on the board, among them a combination lock and a ROM.
- **How reliable:** 96% of fresh random designs (3-16 registers) are bit-exact against Quartus on the first build
  (115/120; small designs 80/80), none fail to route.
- **Left for the goal:** **M7** — generate the empty-design baseline from models instead of one Quartus compile
  (94.8% of its core bits today).
- **After the goal:** multipliers (M10), more pins and clocks (M11), RAM, Cyclone IV E.
- **Waiting for you:** OK to board-test the multiplier design? examples/mul.v (`hwtests/multest.py`) is exact against
  Quartus's forced build, timing and gate PASS, periphery identical; a multiplier configured by our assembler is a new
  kind of file, so I haven't loaded it.
- **Running now:** nothing heavy; next: more multiplier shapes (other widths, signed).

## Milestones

| Milestone | State |
|---|---|
| (A) Quartus-free blinky | done 2026-11-25 |
| M1 vertical routing · M2 I/O cells · M3 register controls · M4 combination lock · M5 timing model | done 2026-11-25..28, all on the board |
| M8 M9K ROM in the flow | done 2026-11-30, board 16/16 |
| M9 long wires (R24, C16) in the database | done 2026-11-30 |
| M6 first build exact without the correction loop | done 2026-12-01: 115/120 fresh designs (96%) |
| M7 baseline from models | 94.8% of core bits (parked: I/O tile cells, periphery) |
| **M10 multipliers (DSP)** | **current: a multiply design exact offline; board test waiting for the OK** |
| M11 more I/O and clocks | later (needs a new test-bench sketch; user 2026-11-26: not now) |

## Details

### Components

| Component | State | Estimate |
|---|---|---|
| Bitstream format, CRCs, LUTs, LE configuration | decoded; byte-exact assembly of whole designs | ~95% |
| Routing inside a LAB | die-wide rules, exact | ~95% |
| R4 (horizontal) | drivers, continuations, taps | ~90% |
| C4 (vertical) | drivers, taps, corner turns R4 ↔ C4, C4 → C4; refusals per position | ~80% |
| Long wires R24 / C16 | database wires, 352 learnt hop keys (held out 4,903 / 4,906 right) | ~75% |
| Clock | global clock over all LAB-clock regions and both spine segments, to registers and the M9K | ~75% |
| Control signals | enable, async / sync clear; enable + sync clear in one LAB not yet | ~75% |
| I/O | D1..D4, D5 as nextpnr cells over a pin path library; all 624 I/O slots classified | ~55% |
| Memory (M9K) | ROM through the whole flow; RAM not yet | ~70% |
| Multipliers (DSP) | 8 x 8 unsigned multiply through `make design`'s flow, exact offline (operand shape of the corpus) | ~65% |
| nextpnr integration | uarch, database from our models (~4 min parallel build), `make design` | ~95% |
| Timing model | from Quartus timing reports; nextpnr 11-16% above Quartus | ~65% |
| Baseline from models | LAB pattern, M9K / multiplier / spine columns, I/O slot and pin-function rules: 94.8% of core bits | ~50% |

### On the board

All exact against Quartus's build with our placement and routing forced (except one RCF-mode bit), timing positive,
gate PASS, periphery identical before loading.

| Design | Flow | D5 |
|---|---|---|
| blinky, 3 LABs in one row | `make blinky` (our own placer) | 2.8608 Hz |
| blinky, 3 LABs in one row | `make npnr-blinky` | 2.8607 Hz |
| blinky over X6 / X8 / X10 (R4) | ypnr `--labs` | 2.8610 Hz |
| blinky over rows 3 and 7 (C4) | nextpnr, forced row split | 2.8610 Hz |
| blinky, output pin as a nextpnr cell | `make npnr-blinky-io` | 2.8611 Hz |
| D1..D4 → registers → D5 | `make npnr-pins` | 16/16 |
| counter with enable / async clear / sync clear from D1 | `make npnr-cnt-en` / `-clr` / `-sclr` | all right |
| combination lock on D1..D4 | `make npnr-lock` | 24/24 steps |
| 16-word ROM, address from D1..D4 | `make design V=examples/rom.v TOP=rom` | 16/16 (twice) |

### M6 in detail (done)

- Fresh 60-design measurements (none seen before; exact against Quartus's forced build):

  | | first build exact | unroutable | exact after corrections |
  |---|---|---|---|
  | 2026-11-29, before long wires | 50/60 (83%) | 7 | 53/60 |
  | 2026-11-30, with long wires | 53/60 (88%) | 0 | 57/60 |
  | 2026-11-30, relearnt corner / C4 tables (rd700-759) | 48/60 (80%) | 0 | 59/60 |
  | 2026-11-30, A/B old vs relearnt tables (rd800-844) | 40/45 vs 40/45 (89%) | 0 | 40 vs 42 |
  | 2026-12-01, A/B 3 vs 5 uses per key (rd900-944) | 37/45 vs 39/45 | 0 | 43 vs 42 |
  | **2026-12-01, strict tables (rd1000-1059)** | **58/60 (97%)** | 0 | 59/60 |
  | **2026-12-01, strict tables (rd1100-1159)** | **57/60 (95%)** | 0 | 60/60 |

- Reached with long wires in the database (M9) and stricter evidence per key (5 uses at 3+ positions) for
  long-wire hops, corner turns and C4 taps.
- Bigger designs (5-37 LEs): first build 10/20 (rd1200-1219), 17/20 a day later (rd1300-1319, the corrections learnt
  meanwhile carry over); all route and end exact. A corner corpus (X1-7, Y2-6) didn't help (A/B 16 vs 17).
- Also open: freeze the learned corrections so builds are reproducible; designs of 30-60 LEs; the correction loop can
  overwrite a verified correction with a refusal learnt with another route.

### M7 in detail

`basegen.py` regenerates 94.8% of the baseline's 25,509 core cells (2 wrong): the LAB pattern, the M9K, multiplier
and clock-spine columns, and 116 I/O-slot rules (slot classes from fitter outcomes, pin functions from Intel's pin
table). Left: ~1,330 I/O tile cells that neither explains, and the periphery frames. Done when it writes a file byte-identical to lo_quartus_0000.rbf and `make design` uses it.

### Working rules

Each task gets a time box; when it stops producing results it is parked with a note. Each milestone ends with a board
run, or a byte-exact check where the board can't show it. The test bench stays as it is (D1..D5) until it limits us.
