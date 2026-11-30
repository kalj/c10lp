# Status

Updated 2026-12-01 00:21. History and reasoning: RESEARCH_LOG.md.

## Summary

**Goal:** small Verilog designs → Yosys → nextpnr → our assembler → a working bitstream for the 10CL016 (Arduino MKR
Vidor 4000), without Quartus. **About 95% there.**

- **Works today:** `make design V=FILE TOP=MODULE` turns a Verilog file into a bitstream: LUT logic, registers with
  enable / async / sync clear, inputs D1..D4, output D5, and one ROM (`$readmemh`, up to 512 × 4). Eleven designs run
  on the board, among them a combination lock and a ROM.
- **How reliable:** 88% of fresh random designs (3-16 registers) are bit-exact against Quartus on the first build,
  none fail to route; 95% after the correction loop.
- **Left for the goal:**
  1. **M6** — first build exact without the Quartus correction loop: 88% → 95% (current).
  2. **M7** — generate the empty-design baseline from models instead of one Quartus compile: 94.6% of its core bits.
- **After the goal:** multipliers (M10), more pins and clocks (M11), RAM, Cyclone IV E.
- **Waiting for you:** nothing.
- **Running now:** an A/B test of stricter evidence per key for the corner and C4 tables (45 fresh designs each way).

## Milestones

| Milestone | State |
|---|---|
| (A) Quartus-free blinky | done 2026-11-25 |
| M1 vertical routing · M2 I/O cells · M3 register controls · M4 combination lock · M5 timing model | done 2026-11-25..28, all on the board |
| M8 M9K ROM in the flow | done 2026-11-30, board 16/16 |
| M9 long wires (R24, C16) in the database | done 2026-11-30 |
| **M6 first build exact without the correction loop** | **current: 88% of fresh designs (target 95%)** |
| M7 baseline from models | 94.6% of core bits (parked: I/O tile cells) |
| M10 multipliers (DSP) | next after M6 / M7 |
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
| Multipliers (DSP) | decoded (data/dsp.json); not in the flow | ~10% |
| nextpnr integration | uarch, database from our models (~4 min parallel build), `make design` | ~95% |
| Timing model | from Quartus timing reports; nextpnr 11-16% above Quartus | ~65% |
| Baseline from models | LAB pattern, M9K / multiplier / spine columns, I/O slot rules | ~50% |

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

### M6 in detail

- Fresh 60-design measurements (none seen before; exact against Quartus's forced build):

  | | first build exact | unroutable | exact after corrections |
  |---|---|---|---|
  | 2026-11-29, before long wires | 50/60 (83%) | 7 | 53/60 |
  | 2026-11-30, with long wires | 53/60 (88%) | 0 | 57/60 |
  | 2026-11-30, relearnt corner / C4 tables (rd700-759) | 48/60 (80%) | 0 | 59/60 |
  | 2026-11-30, A/B old vs relearnt tables (rd800-844) | 40/45 vs 40/45 (89%) | 0 | 40 vs 42 |

- First-build errors left are mostly C4 taps, corner turns (R4 → C4) and C4 → C4 continuations. 1,500 more diagonal
  builds didn't change the first-build rate (A/B tie); C4 → R4 turns kept to the first 62 keys (the new corpus's ~430
  broke the named designs). Next lever: stricter evidence per key (A/B running).
- Also open: freeze the learned corrections so builds are reproducible; designs of 30-60 LEs; the correction loop can
  overwrite a verified correction with a refusal learnt with another route.

### M7 in detail

`basegen.py` regenerates 94.6% of the baseline's 25,509 core cells (2 wrong): the LAB pattern, the M9K, multiplier
and clock-spine columns, and 35 I/O-slot rules. Left: ~1,380 I/O tile cells that slot classes alone don't explain,
and the periphery frames. Done when it writes a file byte-identical to lo_quartus_0000.rbf and `make design` uses it.

### Working rules

Each task gets a time box; when it stops producing results it is parked with a note. Each milestone ends with a board
run, or a byte-exact check where the board can't show it. The test bench stays as it is (D1..D5) until it limits us.
