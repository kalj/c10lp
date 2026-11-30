# Status and plan

Updated 2026-11-30 20:35. Where the toolchain stands, the plan, and what's next. History and reasoning are in
RESEARCH_LOG.md.

## Goals

- **(A) Quartus-free blinky on the Vidor's 10CL016:** done 2026-11-25 (`make blinky`: Verilog → Yosys → our place,
  route and assembler → bitstream → runs on the board).
- **(B) A usable open toolchain for Cyclone 10 LP / Cyclone IV E:** small designs written in Verilog go through
  Yosys → nextpnr → our assembler to a working bitstream, with real I/O, clocking, control signals and ROMs, without
  Quartus. About **95%** there. What's left for (B): first-build exactness without the Quartus correction loop (M6,
  88% → 95%) and the empty-design baseline from models instead of one Quartus compile (M7).

## Status by component

| Component | State | Estimate |
|---|---|---|
| Bitstream format, CRCs, LUTs, LE configuration | decoded; byte-exact assembly of whole designs | ~95% |
| Routing inside a LAB (local lines, LUT inputs, feedback) | die-wide rules, exact | ~95% |
| Horizontal routing (neighbour links, R4) | drivers, continuations, taps; held-out R4 → line 131/187, 0 wrong | ~90% |
| Vertical routing (C4) | drivers, taps, corner turns R4 ↔ C4, C4 → C4 continuations; refusals learned per position; X12's drivers 4 frames later | ~80% |
| Long wires (R24, C16) | database wires; 352 learnt hop keys (held out 4,903 / 4,906 right), C16 → R4 exits only where solved exactly | ~75% |
| Clock | global clock over several LAB-clock regions and both spine segments; to registers and the M9K | ~75% |
| I/O | D1..D4 in and D5 out as nextpnr cells over a pin path library; all 624 I/O slots classified | ~55% |
| Control signals (clock enable, resets) | enable, async and sync clear through nextpnr, all on the board; enable + sync clear in one LAB (slot 3) not yet | ~75% |
| Memory (M9K) | ROM (≤ 512 words × 4 bits, `$readmemh`) through `make design`, on the board; RAM not yet | ~70% |
| Multipliers (DSP) | decoded earlier (data/dsp.json); not in the flow | ~10% |
| nextpnr integration | Himbächel uarch, database from our models (parallel build, ~4 min), I/O, controls, M9K, long wires, timing, `make design` | ~95% |
| Timing model | delays per resource type and cell arc from Quartus timing reports; nextpnr 11-16% above Quartus | ~65% |
| Baseline from models (M7) | LAB pattern, M9K / multiplier / spine columns, I/O slot rules: 94.6% of core bits, 2 wrong | ~50% |

**Stress test** (random register networks, 3-16 registers, none seen before; exact against Quartus's build with our
placement and routing forced): **53/60 exact on the first build (88%), 0 unroutable**, 57/60 after the correction loop
(2026-11-30, with long wires; before them 50/60 and 7 unroutable).

## On the board

All exact against Quartus's build with our placement and routing forced (except one RCF-mode artifact bit), timing
positive, gate PASS, periphery identical before loading.

| Design | Flow | D5 |
|---|---|---|
| blinky, 3 LABs in one row | `make blinky` (Yosys → ypnr → asm) | 2.8608 Hz |
| blinky, 3 LABs in one row | `make npnr-blinky` (Yosys → nextpnr → asm) | 2.8607 Hz |
| blinky spread over X6/X8/X10 (R4 wires) | ypnr `--labs` | 2.8610 Hz |
| blinky over rows 3 and 7, 8 LUTs in row 7 (21 C4 wires) | nextpnr, forced row split | 2.8610 Hz |
| blinky with the output pin as a nextpnr cell | `make npnr-blinky-io` | 2.8611 Hz |
| D1..D4 → three registers → D5, Q = (A^B) \| (C&D) | `make npnr-pins` | 16/16 |
| counter with clock enable from D1 | `make npnr-cnt-en` | 2.8611 Hz, holds |
| counter with async clear from D1 | `make npnr-cnt-clr` | 2.8607 Hz, held low |
| counter with sync clear from D1 | `make npnr-cnt-sclr` | 2.8613 Hz, held low |
| combination lock on D1..D4 | `make npnr-lock` | 24/24 steps |
| **16-word ROM in an M9K, address from D1..D4** | `make design V=examples/rom.v TOP=rom`, `hwtests/romtest.py` | 16/16 addresses (twice) |

(Earlier board runs: template blinkies, own routing, third position; see RESEARCH_LOG.md.)

## Milestones

**Working rule:** each task gets a time box; when it stops producing results it is parked with a note and the next one
starts. Each milestone ends with a board run, or a byte-exact check where the board can't show it.

**Done:**
- M1 vertical routing, M2 I/O as nextpnr cells, M3 register controls, M4 a second real design (the lock), M5 timing
  model; `make design V=FILE TOP=MODULE` (2026-11-25..28).
- **M8 M9K ROM in the flow** (2026-11-30): Yosys memory rule → a ROM cell → nextpnr (M9K tiles on the fabric: learned
  taps per column and row phase, address muxes, output selects, global clock) → assembler (mode, contents) → Quartus
  check → board 16/16. rom2 (256 × 4) and rom3 exact offline.
- **M9 long wires in the database** (2026-11-30): R24 / C16 from 1,946 long-distance corpus builds; unroutable stress
  designs gone; exact routes over up to 25 columns.

**Next, in order:**
1. **M6: first build exact without the correction loop (current).** 88% of fresh designs today. The errors left are
   mostly corner turns (R4 → C4) and C4 → C4 continuations: 1,500 more diagonal corpus builds running, then relearn
   and measure on fresh designs. Also: (a) freeze the learned corrections so builds are reproducible; (b) designs of
   30-60 LEs; (c) the correction loop can overwrite a verified correction with a refusal from a round with another
   route. Done when 95% of fresh designs up to 16 registers are exact on the first build.
2. **M7: the baseline from models**, so not even `make baseline` needs Quartus. At 94.6% of the core bits; left: the
   rest of the I/O tiles' core cells (~1,380, not explained by slot classes alone) and the periphery frames. Done when
   `basegen.py` writes a file byte-identical to lo_quartus_0000.rbf and `make design` uses it.
3. **M10: multipliers (DSP blocks)** in the flow, as M8. Done when a small multiply runs on the board.
4. **M11: more I/O and clocks.** Other header pins, a second clock or the PLL; exact offline first. On the board it
   needs an extended test-bench sketch (user, 2026-11-26: not now).
5. **Later:** RAM in the M9K; Cyclone IV E (EP4CE6 / EP4CE15, the same dies as the 10CL006 / 10CL016).

## Waiting for the user

- Nothing open. (User 2026-11-26: keep the current test-bench sketch, D1..D5; raise it again only when it becomes a
  real limitation.)

## Running now

M6: 1,500 diagonal corpus builds (xrkn_c4h) for the corner / C4 learners; then relearn and re-measure on fresh designs.
