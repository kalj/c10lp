# c10lp: an open toolchain for the Cyclone 10 LP on the Arduino MKR Vidor 4000

**In short:**
- **What:** Verilog to bitstream for the Vidor's FPGA (10CL016) with Yosys, nextpnr and our own assembler. No Quartus.
- **Trust:** strict mode certifies a file only if every bit it sets comes from feature bits (formerly: switch codes) measured or proven on this
  chip; anything else is refused, not guessed. Certified files are validated against Quartus's builds and on the
  board.
- **Status:** the current goal, coverage and validation figures are kept in the pinned issue
  [#48 "Project status"](https://github.com/kalj/c10lp/issues/48); the evidence in [`docs/VALIDATION.md`](docs/VALIDATION.md).
- **Start:** `make baseline chipdb strict-db`, then one `make design` line (see "Getting started").

c10lp turns Verilog into a bitstream for the Intel/Altera Cyclone 10 LP 10CL016 on the Arduino MKR Vidor 4000 using
open tools only: Yosys for synthesis, nextpnr for placement and routing, and our own bitstream assembler. Quartus
isn't needed to build or to trust a design. In **strict mode** a bitstream is *certified by construction*: every bit
it sets belongs to a PIP measured on this chip or follows from a proven rule, the file is decoded and proven equivalent to your
design, and anything that can't be certified is refused rather than guessed.

## One mode

Since goal E (2026-12-27, [#93](https://github.com/kalj/c10lp/issues/93)) `make design` has one mode: the file is
**certified by construction**, decoded independently and proven equivalent to your design, or the build is refused
with the PIPs it lacks and what would unblock each. No Quartus is needed to build or to trust it; the Quartus
cross-check is optional validation.

| | |
|---|---|
| **Placement** | anywhere on the die |
| **Logic, I/O** | LUT logic, registers on the 48 MHz clock (enable, asynchronous and synchronous clear); inputs D1..D4, output D5; arithmetic on carry chains |
| **Block memory** | memories of up to 512 words x 9 bits each, with synchronous read: ROMs (`$readmemh`) at 37 checked positions and RAMs (one write port with a write enable, one read port) at 6, where up to 256 words of 10 to 36 bits fit too, without starting contents (29 to 34 bits by position); several per design (`C10LP_ENTRY106=0` turns both off, `C10LP_RAM106=0` the RAMs). Any other memory, and a multiply, is built as logic |
| **Not yet** | larger memories in the blocks, the embedded multipliers, a PLL (goal F) |

Not every design certifies: only the PIPs certified so far are used, so a design whose routing needs others is
refused (the share that certifies, by design size, is on [#48](https://github.com/kalj/c10lp/issues/48)). The old
uncertified flow remains for developers (`DEV_UNCERTIFIED=1`; its files are never certified). Goal C's setup
(certified inside one measured area) is frozen at tag `goal-c` (`GOALD=0`); its record is
[`docs/GOAL_C.md`](docs/GOAL_C.md).

**A snapshot (as of 2026-12-26; the latest figures are on [#48](https://github.com/kalj/c10lp/issues/48)):** goal D is
reached: random designs placed anywhere on the die certify at a high rate (300 / 300 small ones, 60 / 60 with about
100 registers), every one bit-identical to Quartus; strict mode covers 50.5% of the LAB routing PIPs Quartus is seen to
use (the Coverage track aims at 99%); since the #60 fixes (2026-12-17) over 13,000 certified designs have been compared
with Quartus, every one bit-identical (on 2026-12-31 three older holes in the certificate were found and closed, #108: two
certified test designs from 10 December, identical to Quartus, were wrong); seven strict-certified designs from all four
quadrants of the die passed on the board (2026-12-18); a fresh clone reproduces the examples byte for byte.

**How reliable is it?** Fresh random designs are built in strict mode and every certified file is compared bit for bit
with Quartus's build of the same placement and routing; every false certificate ever found is listed in
[`docs/VALIDATION.md`](docs/VALIDATION.md) with its cause and fix, and the current totals are on [#48](https://github.com/kalj/c10lp/issues/48). Every certified
file also decodes completely and its decompiled netlist is proven equivalent to Yosys's; that shows the file is
consistent with the feature bits in our tables, while the tables themselves are tested by the Quartus comparisons and on silicon.

## Getting started

You need Python 3.10+, Yosys, and nextpnr built with this project's `c10lp` architecture: clone it next to this
repository at the pinned commit and apply the routing patch, as in [`nextpnr/README.md`](nextpnr/README.md). To load
designs you need the board with the test-bench sketch (see "Hardware").

```bash
git clone https://github.com/kalj/c10lp && cd c10lp
# nextpnr: see nextpnr/README.md (pinned commit + nextpnr/route-caps.patch, built in ../nextpnr/build)
make baseline          # the empty design the assembler starts from (generated from our models, no Quartus)
make chipdb            # nextpnr's chip database from our tables
make strict-db         # the certified database: certified PIPs only

# a certified build of the combination lock example (no Quartus)
make design V=examples/lock.v TOP=lock NOCHECK=1
openFPGALoader -c usb-blaster out/ypnr_lock.rbf      # load to SRAM (never to flash)
```

A build ends with `STRICT: certified by construction` (or a refusal listing the missing PIPs), then the decode of
the file and `decompile: EQUIVALENT`. The bitstream is `out/ypnr_<TOP>.rbf`.

## Using the toolchain

**Your design.** One Verilog module with these port names:

- `K`: the 48 MHz clock (the Vidor's iCLK); registers are clocked on `K`'s rising edge and start at 0 (any other clock or a starting value of 1 is refused);
- `A`, `B`, `C`, `D`: inputs from header pins D1, D2, D3, D4;
- `Q`: the output, header pin D5.

Unused ports may be left out. See `examples/` for designs (lock, counters with enable / clears, pin logic, ROM,
multiply).

**Building.**

```bash
# certified by construction (no Quartus)
make design V=my.v TOP=mymodule NOCHECK=1
# also cross-checked against Quartus's build of the same routing (validation; needs Quartus)
make design V=my.v TOP=mymodule
```

- `C10LP_REGIONS=x0,y0,x1,y1` restricts placement to a box.
- `C10LP_NO_ENA=1` builds clock enables as logic instead of the LAB's shared enable line; the flow proves that netlist
  equivalent first. The validation tool (`mapping/strictval.py`) retries with it automatically.
- Groups of PIPs added to the certified database are on by default and can be turned off one by one for comparison
  (`C10LP_GOALD_LONG=0`, `C10LP_ENTRY71=0`); each is recorded with its evidence in
  [`docs/DECISIONS.md`](docs/DECISIONS.md).

**Checking.** `python3 flow/certify.py --strict TOP` lists the evidence behind every PIP; `make regress` runs the
board-tested examples against Quartus (needs Quartus); `flow/clonetest.sh` repeats the fresh-clone test.

## Limitations

- **Board and pins.** Only the Vidor's 10CL016, and only header pins D1..D5 and the 48 MHz clock: every MKR header pin
  is shared with the SAMD21, and other FPGA pins (HDMI, SDRAM, flash, NINA) aren't supported (see "Hazards").
- **Strict mode** covers logic, registers, carry chains, small ROM and RAM blocks, clock and I/O; other memories and
  multipliers are built from logic instead. Larger designs certify less often, since they need more of the
  PIPs not yet certified.
- **One clock domain**, no PLL in the flow (the PLL is mapped, not yet used).
- **No timing analysis without Quartus.** The chip database's delays are nominal; a fast design should be checked
  with Quartus (`flow/ycheck.py --timing`).
- **The developer flow** (`DEV_UNCERTIFIED=1`, the former standard mode) is not certified: across the whole die
  it wrote wrong bits in most large designs in the E2 comparison, caught only by Quartus. Don't load its files
  without the Quartus cross-check.

## Hardware

### Loading bitstreams

The SAMD21 on the Vidor is wired to the FPGA's JTAG pins.
1. Install the SAMD core and the USBBlaster library:
   `arduino-cli core install arduino:samd && arduino-cli lib install USBBlaster`.
2. Upload the test bench (the USBBlaster example plus a serial command set):
   `arduino-cli compile -u -p /dev/ttyACM0 -b arduino:samd:mkrvidor4000 sketch/VidorTestBench`.
   It enumerates as `09fb:6001` (needs a udev rule) plus a CDC serial port.
3. Check: `openFPGALoader -c usb-blaster --detect` should report IDCODE `0x020f20dd`.
4. Load to **SRAM only**: `openFPGALoader -c usb-blaster file.rbf`. Never use `-f` (flash). Power-cycling restores
   the Arduino image.

Arduino's flash route (persistent demos only) embeds the bit-reversed bitstream in a sketch. See `flow/vidor_pack.py`,
and run `--check-ttf` against one Quartus build first.

### Test bench

The test scripts use the sketch's serial commands. The SAMD21 drives D1..D4 and reads D5:
- D5 is never driven by the SAMD21.
- D1..D4 are driven only between a successful load and the next load. They are inputs while loading and after
  power-up.
- Every reading checks the D1..D4 readback. A mismatch (another driver on a pin) disarms the bench and stops the run.
- Nothing may be connected to the header during automatic runs.

Without the sketch, `python3 lib/hwtest.py` asks for meter readings (D5 to GND via ≥330 Ω or a meter; jumpers from
D1/D2 to GND).

### Safety rules used here

- SRAM loads only. Only the VidorTestBench sketch.
- Every file passes the safety gate (`lib/gate.py`, or the checks of `make design`): it may differ from its
  reference only in declared cells, frame CRCs and the header.
- Header pins D1..D5 only, with D5 at minimum drive. The 48 MHz clock input (iCLK, PIN_E2) is read only.
- Stop on a failed load, a readback mismatch, or an all-zero control not holding D5 low.
- Don't compile while the board is in use. One JTAG load failed at load average ~16, against 0 failures in ~1,150
  loads on an idle machine.

### Hazards

- **Every MKR header pin is also a SAMD21 GPIO.** D1..D5 = PIN_N3/P3/R3/T3/T2, checked against Arduino's
  `VidorFPGA/constraints/MKRVIDOR4000/vidor_s_pins.qsf`. Unused FPGA pins are tri-stated with weak pull-ups. Don't
  drive other Vidor pins (HDMI, SDRAM, flash, NINA, SAM_INT) without checking what's on the other end.
- **Hand-made routing can make two drivers fight.** The original repo saw driver contention and protective resets.
  Files from the flow are checked against Quartus or certified before loading.

## How it works

**Mapping the bitstream.** Thousands of small probe designs are compiled with Quartus and their bitstreams compared:
which bits a LUT mask, a register setting or a routing PIP sets, at which positions. Three techniques do most of
the work:
- **forced routing:** Quartus can be told to use an exact route (a routing constraints file), so a single PIP
  can be turned on and its bits read off;
- **peeling:** in ~28,000 ordinary Quartus builds whose routes are known, the bits of already known PIPs are
  subtracted, and what remains is attributed to the rest;
- **correlation** (Project X-Ray's method): for a PIP, the bits set in every build that uses it and in none that
  doesn't.

The results are tables of feature bits and rules: LUT positions, LE settings, routing inside and between logic
blocks (LABs), long wires, pins, clocks, block memory and multipliers.

**The open flow.** Yosys synthesises the design. nextpnr places and routes it on a chip database generated from our
tables. Our assembler (`flow/asm.py`) writes the bitstream from the same tables onto a generated empty design.

**Certification.** In strict mode nextpnr only gets certified PIPs, and `flow/certify.py --strict` checks every
PIP of the result. A PIP's feature bits count when they are measured at its own position, follow from a proven rule, or are
solved for its position class from the corpus of Quartus builds and pass a held-out test. They are only used where
Quartus is seen to use the PIP at that position, and a PIP contradicted by a measurement or by Quartus is held.
Two checks follow every strict build, and a failure refuses the file: the strict decoder (`flow/sdecode.py`) must
explain every set bit, and the netlist decompiled from it (`flow/snetlist.py`) must be proven equivalent to Yosys's
with Yosys's own equivalence checker. Both use the same feature bits as the assembler, so they catch assembly errors,
not wrong feature bits; those are tested by the Quartus comparisons and on the board.
Each kind of evidence and every trade-off is
recorded in [`docs/DECISIONS.md`](docs/DECISIONS.md), with how the established open toolchains (Project X-Ray,
Prjtrellis, IceStorm) handle the same question.

## Project background

The bitstream format isn't documented, so this project maps it from the outside and checks the models on the board.
It began as an extension of [14sea/Cyclone_CRAM_Mapper](https://github.com/14sea/Cyclone_CRAM_Mapper) (EP4CE6) and
uses its method: compile small designs with Quartus Prime Lite, compare the bitstreams, model what changes. It has
since grown into a separate toolchain for the Vidor's 10CL016; the upstream's EP4CE6 mapping remains the reference
for the smaller die.

**Goals:** (A) a Quartus-free blinky, reached 2026-11-25; (B) Verilog to a working bitstream without Quartus,
reached 2026-12-01; (C) full reliability without Quartus (certified by construction, validated against Quartus and on
the board, reproducible) inside one measured area, released as tag `goal-c` on 2026-12-11; (D) the same over the
whole chip in practice, reached 2026-12-26; (E) one mode, with no choice between strict and standard, reached 2026-12-27; (F) hard blocks (carry chains, block
memory, multipliers, clocks / PLL), the current goal. In parallel, the **Coverage** track grows the routing database towards 99% of the PIPs Quartus uses. Each goal is an
epic issue; the criteria and where each stands are on [#48](https://github.com/kalj/c10lp/issues/48).

**Clean-room:** only Quartus's outputs from our own designs are used (bitstreams, timing reports, routing
back-annotation, error messages). Quartus's binaries and device databases are never read. See "Legal notes".

- [#48 "Project status"](https://github.com/kalj/c10lp/issues/48) (pinned issue): the current state, goals, open issues, plan.
- [`docs/GOAL_C.md`](docs/GOAL_C.md): the goal C criteria and how each was met; [`docs/HISTORY.md`](docs/HISTORY.md): milestones and board results up to goal C.
- [`RESEARCH_LOG.md`](RESEARCH_LOG.md): the chronological record of every campaign, result and decision.
- [`docs/DECISIONS.md`](docs/DECISIONS.md): the trade-offs behind certification, compared with Project X-Ray,
  Prjtrellis and IceStorm, and how to undo each.

### Detailed mapping results

[`docs/RESULTS.md`](docs/RESULTS.md) has the full account, with the numbers and the tests behind each:

| Topic | In short |
|---|---|
| Die identity | the 10CL016 is the EP4CE15 die and the 10CL006 the EP4CE6 die; frame geometry and CRCs |
| Header checksum | decoded; the chip doesn't check it |
| LUT positions | a closed-form model; 719/719 builds explained, 400/400 random LEs right on silicon |
| Routing inside a LAB | LUT-input selects and direct inputs, predicted blind on silicon (40/40) |
| I/O periphery | format and per-pin settings (pull-up, bus hold, drive, open drain), byte-identical to Quartus |
| Block memory (M9K) | ROM and RAM contents in every layout, port width and RAM mode |
| Registers and control | flip-flop controls, LAB control lines, LE output selects |
| Arithmetic mode | one model for sum and carry, carry-chain counters on silicon |
| Clocks, PLL, multipliers | global clock selects, PLL counters, multiplier mode bits |
| Silicon validation | about 30 board tests, each gate-checked |

## Glossary

Terms follow Project X-Ray and nextpnr where an equivalent exists, and Quartus's own names for the routing resources.
Older code, file names, logs and issues use some earlier terms; they are listed in the last column. During the change,
texts give the earlier term in brackets where a term first appears: PIP (switch), bit (cell), feature bits (code).

| Term | Meaning | Earlier term in code / issues |
|---|---|---|
| **bit** | one configuration bit of the bitstream, addressed here by frame, row and plane (CRAM bit) | cell |
| **PIP** | programmable interconnect point: one connection a routing multiplexer can make, from a source wire to a target wire | switch, hop |
| **mux** | a routing multiplexer: all the PIPs into one target wire, selected by shared bits (a group bit plus a member bit) | |
| **feature** | a named configurable item (a PIP, a LUT setting); its **feature bits** are the bits that turn it on (X-Ray's segbits entries; the unit of FASM, #73) | switch code, code |
| **unknown bits** | set bits that no feature explains | unowned / unexplained cells |
| **R4, C4, R24, C16** | row / column routing wires spanning 4 or 24 / 16 LABs (Quartus's names, kept to match its route listings) | |
| **LOCAL_INTERCONNECT, LE_BUFFER** | a LAB's local lines, and an LE output driving routing (Quartus's names) | line |
| **LAB, LE** | logic array block, logic element (Intel's names; X-Ray: CLB, slice) | |
| **class key** | a kind of PIP: source and target wire type and index, their offset, and the position class. PIPs with one key share their feature bits relative to the LAB, so one solved key covers every position of its class (close to X-Ray's per-tile-type solving, but split further by position) | key |
| **position class** | where a LAB sits: interior, die edge, next to the grid's hole, next to a memory / multiplier column; the same tile type can need different bits in different classes | |
| **corpus** | the set of Quartus builds (and their routes) the features are solved from | |
| **probe** | a small set of designs that force a net through one PIP at a chosen position, plus control builds, compared bit by bit with Quartus (each design is what X-Ray calls a specimen) | aimed build |
| **far span** | a probe's reading of bits along the whole wire, not only near the mux, to catch a feature bit that lies far away | |
| **certified** | a PIP strict mode may use: its feature bits are measured or solved, and no record contradicts them | |
| **held** | a certified PIP or class key withdrawn until a measurement decides (`out/assoc_hold.json`) | |
| **coverage** (formerly D1) | certified PIPs among those Quartus is seen to use; the Coverage track's measure | D1 |

**Evidence and status** (added 2026-12-29; strongest evidence first). Use these instead of loose words like
"validated", "confirmed", "proven", "verified":

| Term | Meaning | Earlier term |
|---|---|---|
| **identical-build evidence** | the PIP is used in one of our designs whose whole bitstream is bit-identical to Quartus's build of the same netlist with our placement and routing forced. Covers every feature bit of every PIP the design uses, anywhere in the file | validated, existence validation |
| **double probe pass** | (retired 2026-12-29, Karl on #74) two independent probe passes at the PIP's own position. It was required because one flaw seemed to have passed one probe; that flaw was a chance far flag, so one probe pass counts again | (retired) |
| **corpus sweep pass** | every feature bit of the PIP set in every Quartus corpus build that uses it (all ~162,000 builds, raw bits), with at least 3 uses (`out/corpus_swept.json`). Shows no feature bit is missing; says nothing about a missing far bit | (new, 29 Dec) |
| **probe pass** | one probe at the PIP's own position found its feature bits complete: set in every honoured specimen, no bit along the far span set with the PIP that they lack, no bit beyond what the controls explain (>= 2 controls). Weaker than identical-build evidence: it tests one position in a handful of builds | confirmed |
| **probe flag** | a probe's screening result against the feature bits at that position: **missing near bit** (a feature bit not set), **far flag** (a far-span bit set with the PIP in every honoured build and in no control, that the features lack), **extra bit** (set with the PIP, not in the features, not in the controls). A flag holds the PIP; it is not yet a flaw. A far flag in particular arises by chance in about 0.1% of the PIPs probed (thousands of far bits, 6 builds, 2 controls) | code cell not set; far flag (to replicate), in records before 2026-12-29 "code lacks a far cell"; possible extra cell |
| **replication** (of a far flag) | a fresh probe run (another seed) that judges the flagged bits and no others: at least 12 honoured builds and 6 controls. Replicated when a flagged bit is set with the PIP in at least 90% of the honoured builds and in no control (`lib/farrule.py` `replicate`); otherwise the flag is withdrawn and the hold lifts. A replicated flag is a **flaw candidate**, not yet a flaw: replication shows the bit is reliably there in these builds, not that it belongs to this PIP | (new) |
| **attribution** (of a flaw candidate) | the test of whose bit it is (Kepler on #74, 2026-12-30, after 225 replicated C4 Y0 flags turned out to be bits of the next hop): the PIP is forced again with the path leaving by a **different next hop** (and a different previous hop where the path allows). If the bit is still set in at least 3 such honoured builds, it stays with the PIP: a flaw. If it is clear there and set with the usual next hop, it is a **companion: it belongs to that hop**; the PIP is confirmed and the bit is recorded as a lead for that hop's features (`lib/farrule.py` `attribute`). Until the test has run, a candidate on a certified PIP is held and one on an uncertified PIP blocks its entry | (new) |
| **measured in the corpus, held out** | feature bits measured on one half of the corpus at the PIP's own position and checked on the other half: set in every use there, clear wherever the destination is undriven, every bit inside the mux's block. Off by default (edge C4 wires, M9K ports); not yet accepted for the strict table | (new) |
| **companion** | a PIP or setting present in every build that uses the PIP being measured, so that its bits look like that PIP's own; told apart only by builds that have the one without the other (false certificate rd270156, 2026-12-31) | (new) |
| **position-measured** | feature bits measured from corpus builds at exactly this position | measured here |
| **class-solved / class-measured / pooled** | feature bits solved or measured for the PIP's class key and applied at every position of the class, not measured at this one. Together: **class-carried** | solved / measured for its class, pooled corner |
| **rule tier** | feature bits from goal C's structural rule, applied at a position (also carried, not measured there) | rule |
| **strict table** | the PIPs strict mode may route over (`out/strict_switches_goald.json`) | certified PIPs |
| **certificate** | a design whose every PIP is in the strict table, whose bitstream decodes with no unknown bits, and whose decompiled netlist Yosys proves equivalent to the netlist Yosys synthesized. That netlist is itself proven equal to the Verilog source. Without that proof the design is refused, whether the two differ, the proof fails, or it runs out of time twice, the second time with ten times the limit (#113). Says nothing about Quartus. Its rules exclude routing through uncertified PIPs or hops Quartus was never seen to route; a refused route made of certified PIPs, the LUT input order and LE configuration rest on identical-build evidence instead (29,489 designs, 0 different; Kepler on #89) | certified by construction |
| **block model** | what a proof takes a memory block to be: `yosys/c10lp_m9k_sim.v`, a 512 x 9 memory with a registered read. Its contents, address and clock are read back from the bitstream or compared with the source, but the model itself is an assumption that the flow, the decompiler and the source proof share. It rests on the designs identical to Quartus's builds and on the board tests, which is why a ROM is certified only at positions with an identical design (#106) | |
| **cross-check** | our bitstream compared with Quartus's build of the same design (our routing forced): **identical** or **different**. A certified design whose cross-check differs, or whose circuit isn't the source's, is a **false certificate** | Quartus check |
| **rim** | a PIP with an end at X <= 2, X >= 37, Y1, Y28 or in the hole's class (`lib/rim.py`); where the first flaws were found, 18 of which were withdrawn as chance verdicts (DECISIONS 2026-12-29); the rim rule stays as an instrument. **Not the same as the edge position class** | (new) |
| **edge** (position class) | LAB positions with X <= 1, X >= 38, Y <= 1 or Y >= 25 (`indegree.pclass`); one of the position classes a class key is split by. Differs from the rim: it has rows 25-27 but not X2, X37 or the hole. Related: **edgecol** (X4-5, X36-38), a class of its own in the entry cuts (#78) | |
| **flaw** | a PIP that was in the strict table and whose feature bits were shown wrong: by a cross-check against real builds, by a missing near bit, or by a far flag that was replicated and whose bit stayed with the PIP in the attribution test. A flag from one probe run alone is no flaw, and neither is a replicated flag whose bit moves with the next hop (a companion) (`docs/goal_d/FLAWS.md`) | faulty code |
| **held** | withdrawn from the strict table because a probe flagged it or a measurement disagrees; lifts on a clean probe, or for a far flag when the replication fails or the attribution test shows a companion | held |
| **deferred** | withdrawn for lack of evidence (the rim rule, decision A); lifts on identical-build evidence, a probe pass or a corpus sweep pass | held (rim deferral) |
| **table tripwire** | the check after any change to the tables the certifier reads (holds, evidence, codes): rebuild the strict table, the router and chip databases, then rebuild the example designs and compare with their recorded bitstreams; a changed example must be re-verified against Quartus before the change is committed | tripwire |
| **evidence run** | a validation run with the rim rule off (`C10LP_RIM_RULE=0`), to gather identical-build evidence for deferred PIPs; its certificates are not load certificates | (new) |

## Repository layout

| Directory | Contents |
|---|---|
| `flow/` | the open flow: design driver (`design.py`), assembler (`asm.py`), certification (`certify.py`), strict decoder (`sdecode.py`), decompiler and equivalence proof (`snetlist.py`), fresh-clone test (`clonetest.sh`), Quartus cross-check (`ycheck.py`), regression (`regress.py`) |
| `nextpnr/` | the `c10lp` nextpnr uarch, the chip database generator (`c10lp_arch_gen.py`) and its helpers |
| `lib/` | shared library: bitstream geometry and CRCs, LUT position model, switch model, Quartus campaign driver (`xdev.py`), safety gate, the forced-routing oracle (`rcfforce.py`) |
| `mapping/` | the mapping campaigns and solvers that produce the tables: probes (`muxenum.py`), peeling (`peel.py`), correlation (`iomatch.py`), analyses, strict-mode tools |
| `hwtests/` | board tests on the Vidor |
| `data/` | derived tables and the corpus manifest |
| `out/` | build cache, local only, except the derived tables the flow reads |
| `templates/`, `examples/` | Verilog designs: Quartus-placed templates and example sources |
| `sketch/` | the VidorTestBench Arduino sketch |
| `docs/` | detailed results, decisions, related work, worker setup, the comments posted upstream |

`selftest.py` (root) re-checks the established mapping results. Scripts run from the repo root.

## Re-deriving the tables (needs Quartus)

Quartus is only needed to re-derive the tables, not to use the toolchain. `corpus.json` lists every Quartus build behind
the mapping results with the SHA-256 Quartus produced here; bitstreams aren't committed.

You need Quartus Prime Lite 21.1 with Cyclone IV E and Cyclone 10 LP (21.1.1 Build 850 was used), Python 3.10+,
`yosys`, and Cyclone_CRAM_Mapper cloned next to this repo.

```bash
make baseline-quartus                        # the empty design compiled by Quartus: must match the generated one
python3 mapping/corpus.py plan --jobs 6      # 7,588 compiles: ~3.9 h at 6 parallel
python3 mapping/corpus.py build --jobs 6     # --only PREFIX for a subset
python3 mapping/corpus.py verify             # expect 7588 identical
python3 selftest.py                          # expect all PASS
```

Builds recompiled from scratch matched `corpus.json` byte for byte; Quartus is deterministic for these settings.
A second machine can run measurement campaigns through a work queue (`docs/WORKER.md`).

On the board (test bench uploaded, header free):
```bash
python3 lib/hwtest.py --auto all                                     # ~1 min
python3 hwtests/silicon_sweep.py board                               # 100 LEs, ~13 min
python3 hwtests/blindtest.py board                                   # rewires, ~5 min
```

## Related work and upstream

- [`docs/RELATED_WORK.md`](docs/RELATED_WORK.md): other efforts on Intel/Altera bitstreams, and why some data
  sources aren't used here.
- [Issue #3](https://github.com/14sea/Cyclone_CRAM_Mapper/issues/3) on the original mapper: six comments so far
  (2026-11-22 .. 2026-12-01) with the cross-die results, the LUT and routing models, the open flow and the goals; the
  texts as posted are in `docs/UPSTREAM_*.md`.

## Community

Questions, results and cross-die comparisons for the Cyclone III / IV E / 10 LP family: the Matrix room [#cyclone-fpga:matrix.org](https://matrix.to/#/#cyclone-fpga:matrix.org) for chat, and [Discussions](https://github.com/kalj/c10lp/discussions) for notes that should last.

## Legal notes (not legal advice)

What this project does and does not do, and why. Licence text quoted from the Quartus Prime Lite 21.1 licence
installed with Quartus (`licenses/license.txt`).

- **Only Quartus outputs, from our own designs.** The project compiles its own small designs and studies what
  Quartus produces: RBF bitstreams, plus documented text outputs, namely timing reports
  (`report_timing -show_routing`), routing back-annotation (`.rcf`) and error messages. It tests the results on its
  own board. It never decompiles, disassembles or instruments Quartus and never reads its device databases (`.ddb`
  and similar). It doesn't use third-party data derived that way either (see `docs/RELATED_WORK.md`).
- **Clause 2.2.7** forbids reverse-engineering the software "except as otherwise permitted by applicable law".
  Nothing here reverse-engineers the software. The bitstream format and the chip's configuration are facts about
  the device.
- **Clause 2.2.8** forbids publishing "the results of any benchmarking or testing of the Licensed Software or use
  such results for Your own software development activities" without Intel's permission. That's probably aimed at
  performance benchmarking, but its wording is broad. In the EU, Software Directive 2009/24/EC Art. 5(3) lets a
  lawful user observe, study and test the functioning of a program while running it, to determine the ideas and
  principles behind it. Art. 8 makes contract terms contrary to that null and void. This project relies on that.
  The licence is governed by Delaware law; how that choice of law interacts with EU mandatory rules is not settled
  here.
- **Database right** (Directive 96/9/EC). The project publishes its own derived model: bit positions validated
  against bitstreams and silicon, in its own format. It doesn't publish dumps of Quartus outputs. No RBF/SOF files,
  timing reports or `.rcf` files are committed; only scripts and derived facts are.
- **Out of scope:** bitstream encryption and security features, and other people's product bitstreams.
- **Precedent:** Project IceStorm, Project X-Ray and Project Trellis built their databases from vendor-tool outputs
  and documented interfaces, under vendor licences with similar clauses.
