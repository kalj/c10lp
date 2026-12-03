# Status

Updated 2026-12-03 22:37. History and reasoning: RESEARCH_LOG.md.

## Summary

**Goals** for the 10CL016 (Arduino MKR Vidor 4000):
- **(A) Quartus-free blinky**: reached 2026-11-25.
- **(B) Small Verilog designs → Yosys → nextpnr → our assembler → a working bitstream, without Quartus**: reached
  2026-12-01 (Quartus is now only the optional cross-check).
- **(C) Full reliability without Quartus**: a file the flow certifies is correct by construction, every bit it sets
  measured or proven, never inferred from statistics; anything else is refused. **Current goal**; done when every
  criterion below holds (section "Goal C"). Milestones R1-R8 lead there. **About 40% done** (R1, R2 done; R3 ~60%: measured switch
  tables 3,309 line selects, 1,461 drivers, 2,803 corners; R4 started: the strict database works, but no design routes
  in it yet; the examples' hops 66% certifiable, missing mostly neighbour links, C4 drivers, corners and taps).

- **Works today:** `make design V=FILE TOP=MODULE` turns a Verilog file into a bitstream: LUT logic, registers with
  enable / async / sync clear, inputs D1..D4, output D5, one ROM (`$readmemh`, up to 512 × 4) and an 8 × 8 multiply. Twelve designs run
  on the board, among them a combination lock, a ROM and a multiply.
- **How reliable:** without the Quartus cross-check, `certify.py` grades a file from the evidence behind every hop
  (soft, statistical): latest fresh runs 100/100 exact on the first build, 57/60 small and 27/40 bigger designs
  certified, no false certificate since the legality check. Goal C replaces this with certification by construction.
- **No Quartus needed:** `make baseline` generates the empty design (rules + a defaults table, byte-identical to
  Quartus's); `make design ... NOCHECK=1` runs with no Quartus at all.
- **Focus (user 2026-12-01): goal C**, full reliability instead of best effort. More features (RAM, multiplier
  shapes, pins) wait until then. Criteria and milestones below.
- **Waiting for you:** nothing.
- **Running now:** plan (2026-12-03 evening, agreed): broad corpus measurement has reached diminishing returns, so (1)
  get a first design to route and certify strictly by searching placement regions (mapping/strictsearch.py: pins
  here, lock and cnt_clr on the worker, r3-020), then (2) continue R5, the decoder (flow/decode.py). This machine at
  50% while the user uses it; the worker at 75% (ECO mode, no reset since).
- **Second machine:** a Claude Code worker session on the 7950X, through the private queue kalj/c10lp-queue
  (`docs/WORKER.md`). About 9 h of measurement there overnight; it went down abruptly at ~01:55 (no error logged;
  power or PSU), nothing lost; heavy jobs now use at most 16 parallel fits.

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
| **(C) full reliability without Quartus** | **current: criteria C1-C7, milestones R1-R8 below** |
| M11 more I/O and clocks | later (needs a new test-bench sketch; user 2026-11-26: not now) |

## Details

### Goal C: full reliability without Quartus

A certified file is correct by construction. Every bit it sets comes from one of:
- **the baseline**, generated and byte-identical to Quartus's;
- **a proven rule**: LUT masks, LE modes and controls, the die-wide routing rules, each a complete decode or checked
  against all corpus uses with 0 contradictions;
- **a measured switch**: a mux code measured with the RCF oracle (Quartus forced to use exactly that switch), every
  input of the mux, so shared cells are part of the measurement. Codes are accepted **per position class** (tile
  type, the Trellis / X-Ray standard; user 2026-12-01): measured identical at 3 or more positions of the class, then
  valid at every position of it. Classes: column class (X mod 8), row phase (Y mod 4), with special columns (X12,
  X29 before the clock spine, the M9K / multiplier neighbours) and the die edges as classes of their own.

No bit rests on a pattern learnt from random designs and extrapolated to a new position. Strict mode builds
nextpnr's database from measured switches only, so every route it finds is certifiable; a design that needs anything
else is refused. What remains are three stated, tested assumptions: all positions of a class have the same codes
(every new measurement must match its class's code; legality evidence is positive only: a refusal in a probe
doesn't show a switch is absent, 2026-12-02),
separate muxes' settings are independent (SRAM configuration), and
Quartus's forced build is the reference.

Done when all of these hold with frozen tables:

| # | Criterion | Today |
|---|---|---|
| C1 | **By construction:** strict mode certifies only files whose every set bit is baseline, proven rule or a switch code measured for that position's class (identical at >= 3 positions of the class, no contradicting measurement anywhere); `certify.py --strict` lists the source of every bit | **first strictly certified design: pins (2026-12-03)**, every hop a proven rule or measured (14 pin path hops by correlation, X-Ray's method); examples' hops otherwise 74% certifiable; lock / counters not yet |
| C2 | **Coverage:** every switch kind the flow uses (LAB lines, R4, C4, corners, long wires, pin paths, clock, M9K and multiplier ports) measured over a region large enough that at least 90% of small (3-8 registers) and 70% of bigger (10-37 registers) fresh designs place, route and certify in strict mode | line selects: 3,370 codes accepted per class; drivers: 1,772; corners: 2,809; neighbour links: 76 (5 more held out: they disagree with the switch model); corners pooled over the regular classes (2026-12-03, docs/DECISIONS.md): 533 keys; strict mode: 0 designs route yet; 400 sampled core connections: 28.5% strictly routable (10.5% before pooling), 64% need 1-2 more switches |
| C3 | **Assumptions tested:** composition (designs combining many measured switches at once) exact against Quartus in every case of a test set | not started |
| C4 | **Validation:** 0 false certificates among at least 300 strict-certified fresh designs, each cross-checked by Quartus afterwards (a check on the assumptions, not the proof) | strict: 2 certificates cross-checked: the first false (pin path hops had been counted as proven; fixed), the second (pins) bit-identical to Quartus; soft grade: 1 false in about 190 |
| C5 | **Independent checks:** every certified file passes the decoder (each set bit explained, no unknown bits) and decompiles to a netlist proven equivalent to Yosys's | not built |
| C6 | **Silicon:** at least 5 new strict-certified designs, never cross-checked, pass on the board | 0 |
| C7 | **Reproducible:** a fresh clone with Quartus unreachable builds and certifies the examples byte-identically; `make regress` passes | clone build byte-identical (also on the 7950X: same chip database and tables fingerprint); regress 7/7 |

### Milestones toward C

| # | Milestone | State |
|---|---|---|
| R1 | **Soft certification:** every hop graded by evidence (die-wide rules, per-key evidence from 12,611 Quartus corpus builds and cross-checked designs, legality per hop kind, a ledger of verified hops); `make design NOCHECK=1` prints the verdict; `make regress` | done 2026-12-01: latest fresh runs small 57/60, bigger 27/40 certified, all exact; about 190 soft certificates, 1 false (rd1824, before the legality check) |
| R2 | **Measurement harness:** a general RCF-oracle enumerator: for a mux at a position, force each input in turn (many non-interfering muxes per build), record cells and legality; checked against today's models where those are clean | done 2026-12-01 (LAB-line selects): 99% of checkable measured codes equal the model's, repeats identical; pitfalls designed out (shared mux cells, stray pairs, the target LE's own cells: codes must hold with both LE slots N0 / N14, contamination between probes); drivers with their own layout (isolated sources): 1,307 codes equal the model's |
| R3 | **Measured classes:** LAB-line selects for every position class (3 positions each), then drivers, corners, continuations; class table and `certify.py --strict` on it | under way (~60%): class tables 3,309 line selects, 1,461 drivers, 2,803 corners (peeling decoder + probes, ~45,000 forced fits and ~33,000 corpus builds). Driver keys were stuck below 3 positions for want of references (a slot's drivers sit within a few rows): anchors, the base route and a 3-row distance fixed that (cross-base references rejected: they removed true cells). Open: neighbour links (anchors next), corners for specific gaps |
| R4 | **Strict database:** nextpnr built from measured switches only (plus proven rules); small designs place, route and certify by construction (C2 for small) | started 2026-12-02 (~30%): **pins routes and certifies strictly and matches Quartus bit for bit** (region X19Y13-X20Y14). Pin paths measured by correlation (1,208 long-wire codes); strict database offers only certifiable pin paths; LE13 / LE15 left out (no local feedback); placement search (strictsearch.py) for lock / counters running (worker r3-020, cnt_sclr here); next obstacle there: enable / control signals inside a LAB |
| R5 | **Decoder and equivalence:** decoder with unknown-bit report; decompile to a netlist and prove it equivalent to Yosys's (C5) | started 2026-12-03 (~5%): flow/decode.py step 1, line selects from the bitstream alone; exact where the tables are complete; 194 false decodes on Quartus builds where the real source isn't tabled (so the decoder must know every switch kind before its unknown-bit report is meaningful) |
| R6 | **Composition and validation:** C3 test set; 300 strict-certified fresh designs cross-checked (C4) | |
| R7 | **Wider coverage:** the region extended for bigger designs; M9K and multiplier ports, pin paths, clock measured (C2 complete) | |
| R8 | **Silicon and release:** 5 strict-certified designs on the board, clone test, frozen tables (C6, C7) | |

How the other open toolchains do it (sources read 2026-12-01, RESEARCH_LOG.md): IceStorm decompiles each bitstream and
proves it equivalent to the source in Yosys, and trusts its database because every vendor bitstream decompiles to
equivalent Verilog; Trellis and X-Ray decode vendor builds and flag bits no database entry explains ("unknown"), and
their fuzzers enumerate every setting of a mux rather than sampling random designs. R2-R4 are that enumeration.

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
| 8 x 8 multiply in an embedded multiplier, operands from D1..D4 | `make design V=examples/mul.v TOP=mul` | 16/16 (twice, two routes) |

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
