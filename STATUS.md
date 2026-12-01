# Status

Updated 2026-12-01 10:53. History and reasoning: RESEARCH_LOG.md.

## Summary

**Goals** for the 10CL016 (Arduino MKR Vidor 4000):
- **(A) Quartus-free blinky**: reached 2026-11-25.
- **(B) Small Verilog designs → Yosys → nextpnr → our assembler → a working bitstream, without Quartus**: reached
  2026-12-01 (Quartus is now only the optional cross-check).
- **(C) Reliable without Quartus**: the flow either certifies a file as correct or refuses it, and a certified file is
  trustworthy without Quartus. **Current goal**; done when every criterion below holds (section "Goal C").

- **Works today:** `make design V=FILE TOP=MODULE` turns a Verilog file into a bitstream: LUT logic, registers with
  enable / async / sync clear, inputs D1..D4, output D5, one ROM (`$readmemh`, up to 512 × 4) and an 8 × 8 multiply. Twelve designs run
  on the board, among them a combination lock, a ROM and a multiply.
- **How reliable:** best effort today. Bit-exact against Quartus on the first build: 120/120 fresh small designs
  (3-8 registers) and 23/30 bigger ones (10-37 registers) in the latest runs. Without the Quartus cross-check a user
  can't tell which file is right.
- **No Quartus needed:** `make baseline` generates the empty design (rules + a defaults table, byte-identical to
  Quartus's); `make design ... NOCHECK=1` runs with no Quartus at all.
- **Focus (user 2026-12-01): goal C**, conservative instead of best effort. More features (RAM, multiplier shapes,
  pins) wait until then. Criteria and plan (V1-V5) below.
- **Waiting for you:** nothing.
- **Running now:** certification validation on 60 new bigger designs (rd1800-1859).

## Milestones

| Milestone | State |
|---|---|
| (A) Quartus-free blinky | done 2026-11-25 |
| M1 vertical routing · M2 I/O cells · M3 register controls · M4 combination lock · M5 timing model | done 2026-11-25..28, all on the board |
| M8 M9K ROM in the flow | done 2026-11-30, board 16/16 |
| M9 long wires (R24, C16) in the database | done 2026-11-30 |
| M6 first build exact without the correction loop | done 2026-12-01: 115/120 fresh designs (96%) |
| M7 baseline from models | done 2026-12-01: rules for 96.6% of the core + a defaults table; byte-identical |
| M10 multipliers (DSP) | done 2026-12-01: 8 x 8 multiply on the board 16/16 |
| (B) Verilog → bitstream without Quartus | done 2026-12-01 |
| **(C) reliable without Quartus** | **current: criteria C1-C6 below; V1 certify in testing, regression suite in place** |
| M11 more I/O and clocks | later (needs a new test-bench sketch; user 2026-11-26: not now) |

## Details

### Goal C: reliable without Quartus (criteria)

Reached when all of these hold at once, with the tables frozen (one tables fingerprint, `make design` prints it):

| # | Criterion | Today |
|---|---|---|
| C1 | **No false certificate:** a validation set of fresh random designs, never used for learning, built with `make design NOCHECK=1` and then cross-checked by Quartus: 0 certified designs differ, with at least 300 certified designs in the set (rule of three: false-certificate rate below 1% at 95% confidence) | 1 false in about 100 certificates (rd1824, an illegal C4 → C4 hop; legality evidence being added) |
| C2 | **Useful:** in that set, at least 90% of small designs (3-8 registers) and at least 70% of bigger ones (10-37 registers) certified | small 27/60, bigger 25/60 (latest run) |
| C3 | **Independent checks:** every certified file passes the decoder (each set bit explained by the design's features plus the baseline, no unknown bits; V2) and decompiles to a netlist proven equivalent to Yosys's (V3) | not built |
| C4 | **Every feature graded:** ROM (M9K) and multiplier taps and ports are graded too; all board-tested examples certified on rebuild | 5/7 examples (ROM, multiply not graded) |
| C5 | **Silicon:** at least 5 new designs that were certified and never cross-checked by Quartus pass on the board | 0 |
| C6 | **Reproducible:** a fresh clone with Quartus unreachable builds and certifies the examples byte-identically; `make regress` passes | clone build byte-identical (lock, multiply, chip database); regress 7/7 |

### Plan: verified output without Quartus

The aim: never hand out a wrong file. A design is certified only when every bit we set is backed by evidence that
holds independently of the rest of the design; otherwise it is refused, with the weak hops named. Measured as: false
certificates on fresh designs cross-checked by Quartus (must be 0), and the share certified (to raise).

How the other open toolchains do it (sources read 2026-12-01, RESEARCH_LOG.md): IceStorm decompiles each bitstream and
proves it equivalent to the source in Yosys, and trusts its database because every vendor bitstream decompiles to
equivalent Verilog; Trellis and X-Ray decode vendor builds and flag bits no database entry explains ("unknown"); their
fuzzers enumerate every setting of a mux rather than sampling random designs. Our tables are learnt statistically from
random corpora, so we add evidence grades on top.

| Step | What | State |
|---|---|---|
| V1 certify | every hop graded by evidence: die-wide rules, per-key evidence from 12,611 Quartus corpus builds and from cross-checked stress designs (keys used at >= 3 positions, never contradicted), a ledger of hops verified alone; `make design NOCHECK=1` prints the verdict; `make regress` (7/7 examples pass) | in testing: 0 false certificates so far; 27/60 small, 1/30 bigger certified before the design evidence (re-grade), one key-backed wrong hop seen |
| V2 decoder | our bitstream → features with our models, "unknown bits" listed (as Trellis / X-Ray); on Quartus's corpus builds it measures each table, on our own files every set bit must be explained | next |
| V3 equivalence | decompile our file to a netlist, prove it equal to Yosys's netlist (Yosys equiv, as IceStorm's check.sh) | after V2 |
| V4 exhaustive tables | per mux type and position class, force every input with the RCF oracle (Trellis-style enumeration) instead of corpus statistics; prioritised by what V1 refuses most | ongoing |
| V5 bigger designs | 30-60 LEs: first-build exact and certified shares up (the weak hops V1 names) | ongoing |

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
| Multipliers (DSP) | 8 x 8 unsigned multiply (the corpus's operand shape) through the flow, on the board; other widths / signed not yet | ~70% |
| nextpnr integration | uarch, database from our models (~4 min parallel build), `make design` | ~95% |
| Timing model | from Quartus timing reports; nextpnr 11-16% above Quartus | ~65% |
| Baseline from models | rules (LAB pattern, M9K / multiplier / spine columns, I/O slots, pin functions) for 96.6% of the core cells; the rest and the periphery in data/defaults_10cl016.json | ~95% (rules: core ~97%, periphery 0%) |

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

### M7 in detail (done)

`basegen.py --write` (`make baseline`) builds the all-zero baseline without Quartus: rules 1-5 give 24,182 of the
25,037 core cells (96.6%); `data/defaults_10cl016.json` adds the other 855, clears 2 and holds the periphery frames'
19,068 set bits, all as positions of unknown meaning (the approach of Project Trellis's base configs and X-Ray's
required features). The output equals Quartus's build byte for byte (SHA-256 checked on every run). Shrinking the table:
the periphery from `periph.py`'s per-pin models, then the I/O tile cells.

### Working rules

Each task gets a time box; when it stops producing results it is parked with a note. Each milestone ends with a board
run, or a byte-exact check where the board can't show it. The test bench stays as it is (D1..D5) until it limits us.
