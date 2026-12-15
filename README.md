# c10lp: an open toolchain for the Cyclone 10 LP on the Arduino MKR Vidor 4000

**In short:**
- **What:** Verilog to bitstream for the Vidor's FPGA (10CL016) with Yosys, nextpnr and our own assembler. No Quartus.
- **Trust:** strict mode certifies a file only if every bit it sets is measured or proven, and refuses otherwise.
  Validated: 100% of small and 98-99% of bigger fresh designs certified; since the last rule fix 830 certified, 0
  false, each bit-identical to Quartus's build ([`docs/VALIDATION.md`](docs/VALIDATION.md)); certified files work on
  the board.
- **Scope:** LUT logic, registers (enable, clears), inputs D1..D4, output D5, up to about 37 registers. Not yet in
  strict mode: block memory, multipliers, carry chains.
- **Start:** `make baseline chipdb strict-db`, then one `make design` line (see "Getting started").

c10lp turns Verilog into a bitstream for the Intel/Altera Cyclone 10 LP 10CL016 on the Arduino MKR Vidor 4000 using
open tools only: Yosys for synthesis, nextpnr for placement and routing, and our own bitstream assembler. Quartus
isn't needed to build or to trust a design. In **strict mode** a bitstream is *certified by construction*: every bit
it sets comes from a switch measured on this chip or a proven rule, the file is decoded and proven equivalent to your
design, and anything that can't be certified is refused rather than guessed.

## Capabilities

| | Strict mode (certified) | Standard mode (graded) |
|---|---|---|
| **Logic** | LUT logic, registers on the 48 MHz clock with clock enable, asynchronous and synchronous clear | the same |
| **I/O** | inputs D1..D4, output D5 | the same |
| **Block memory, multipliers** | not yet (refused) | one ROM up to 512 × 4 (`$readmemh`); an 8 × 8 unsigned multiply |
| **Design size** | validated up to 37 registers (the measured area: 42 LABs, X4-X9 / Y8-Y14) | small designs (tens of LEs) |
| **What you get** | "certified by construction", or a refusal naming the uncertified hops; a full decode and an equivalence proof | a graded verdict (the evidence behind every routing hop) and an optional Quartus cross-check |

**How reliable is it?** Validated on fresh random designs, each certified file afterwards compared with Quartus's
build of the same placement and routing. Every number below is reproduced from the committed result files by
`mapping/valsummary.py` ([`docs/VALIDATION.md`](docs/VALIDATION.md)). The designs come from one generator and were
placed in one measured area, the distribution the flow was tuned on, so read the rates as coverage there:

- **Coverage:** 100% of small designs (3-8 registers; 300 / 300) and 98-99% of bigger ones (10-37 registers; 196 / 200
  and 99 / 100) are certified.
- **Correctness:** since the last fix to the certification rules, 830 certified designs, every one bit-identical to
  Quartus's build, 0 false (the false-certificate rate on this distribution below about 0.4% per design). Earlier
  rounds found false certificates; each is listed in `docs/VALIDATION.md` with its cause and fix.
- **Self-consistency:** every certified file decodes completely (no unknown bits) and its decompiled netlist is
  proven equivalent to Yosys's. This uses the same switch codes as the assembler, so it shows the file is consistent
  with them, not that a code is right; the codes are tested by the Quartus comparisons and on silicon.
- **Silicon:** strict-certified files that were never compared with Quartus passed on the board (5 / 5); twelve designs
  in all have run on the Vidor, among them a combination lock, counters, a ROM and a multiply.
- **Reproducible:** a fresh clone with Quartus unreachable rebuilds the examples byte for byte; routing is
  deterministic (no time limits decide a result) and two machines produce identical files.

Details and the evidence behind each number: [`docs/GOAL_C.md`](docs/GOAL_C.md); the current state: the pinned issue [#48 "Project status"](https://github.com/kalj/c10lp/issues/48).

## Getting started

You need Python 3.10+, Yosys (0.66 used), and nextpnr built with this project's `c10lp` architecture: clone it next
to this repository at the pinned commit and apply the routing patch, as in [`nextpnr/README.md`](nextpnr/README.md).
To load designs you need the board with the test-bench sketch (see "Hardware").

```bash
git clone https://github.com/kalj/c10lp && cd c10lp
# nextpnr: see nextpnr/README.md (c54af70 + nextpnr/route-caps.patch, built in ../nextpnr/build)
make baseline          # the empty design the assembler starts from (generated from our models, no Quartus)
make chipdb            # nextpnr's chip database from our tables (a few minutes)
make strict-db         # the strict database: measured and proven switches only (~5 minutes)

# a strict, certified build of the combination lock example
C10LP_REGIONS=4,8,9,14 C10LP_STRICTPLACE=1 make design V=examples/lock.v TOP=lock STRICT=1 NOCHECK=1
openFPGALoader -c usb-blaster out/ypnr_lock.rbf      # load to SRAM (never to flash)
```

A strict build ends with `STRICT: certified by construction` (or the hops it couldn't certify), then the decode of
the file (`decode: ... 0 ambiguous`) and `decompile: EQUIVALENT`. The bitstream is `out/ypnr_<TOP>.rbf`.

## Using the toolchain

**Your design.** One Verilog module with these port names:

- `K`: the 48 MHz clock (the Vidor's iCLK); registers are clocked on `K`;
- `A`, `B`, `C`, `D`: inputs from header pins D1, D2, D3, D4;
- `Q`: the output, header pin D5.

Unused ports may be left out. See `examples/` for designs (lock, counters with enable / clears, pin logic, ROM,
multiply).

**Building.**

```bash
# strict (certified by construction), in the measured area with the connectivity-aware placer
C10LP_REGIONS=4,8,9,14 C10LP_STRICTPLACE=1 make design V=my.v TOP=mymodule STRICT=1 NOCHECK=1
# standard (graded verdict, no Quartus)
make design V=my.v TOP=mymodule NOCHECK=1
# with the Quartus cross-check and safety gate (needs Quartus): the last line says whether the file is safe to load
make design V=my.v TOP=mymodule
```

- `C10LP_REGIONS=x0,y0,x1,y1` is the box nextpnr places in; `4,8,9,14` is the area whose switches have been measured.
- `C10LP_STRICTPLACE=1` assigns logic so that every connection has a measured path before nextpnr routes it.
- `C10LP_NO_ENA=1` builds clock enables as logic (each register's LUT feeds back its output) instead of the LAB's
  shared enable line, which is reachable from the pins in few LABs. The flow proves that netlist equivalent to the
  normal synthesis first. The validation tool (`mapping/strictval.py`) retries with it automatically when a design
  with an enable doesn't certify; for your own design, rerun with it set.
- If a design isn't certified in the area, try again without `C10LP_STRICTPLACE` in another box
  (`mapping/regionscore.py` ranks boxes by how many of their connections are certifiable).

**Checking.** `python3 flow/certify.py --strict TOP` lists the evidence behind every hop; `make regress` runs the
board-tested examples against Quartus (needs Quartus); `flow/clonetest.sh` repeats the fresh-clone test.

## Limitations

- **Board and pins.** Only the Vidor's 10CL016, and only header pins D1..D5 and the 48 MHz clock: every MKR header pin
  is shared with the SAMD21, and other FPGA pins (HDMI, SDRAM, flash, NINA) aren't supported (see "Hazards").
- **Strict mode** covers logic, registers, clock and I/O. Block memory, multipliers and carry chains aren't measured
  yet: designs that use them are refused (arithmetic is built from LUT logic instead). Designs are placed in the
  measured area of 42 LABs (about 590 LEs); larger designs need more measured area.
- **One clock domain**, no PLL in the flow (the PLL is mapped, not yet used).
- **No timing analysis without Quartus.** The chip database's delays are nominal; the test designs run far below
  the 48 MHz clock's limits, but a fast design should be checked with Quartus (`flow/ycheck.py --timing`).
- **Build time:** about 2 minutes for a strict design, most of it the connectivity-aware placer (Python).
- **Standard mode** is graded, not certified: its routing evidence is statistical (good, but not a proof).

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
which bits a LUT mask, a register setting or a routing switch sets, at which positions. Three techniques do most of
the work:
- **forced routing:** Quartus can be told to use an exact route (a routing constraints file), so a single switch
  can be switched on and its bits read off;
- **peeling:** in ~28,000 ordinary Quartus builds whose routes are known, the bits of already known switches are
  subtracted, and what remains is attributed to the rest;
- **correlation** (Project X-Ray's method): for a switch, the bits set in every build that uses it and in none that
  doesn't.

The results are tables of switch codes and rules: LUT positions, LE settings, routing inside and between logic
blocks (LABs), long wires, pins, clocks, block memory and multipliers.

**The open flow.** Yosys synthesises the design. nextpnr places and routes it on a chip database generated from our
tables. Our assembler (`flow/asm.py`) writes the bitstream from the same tables onto a generated empty design.

**Certification.** In strict mode nextpnr only gets switches whose codes are proven or measured, and `flow/certify.py
--strict` checks every hop of the result against those measurements. A switch code counts only when measured
identically at its own position twice, or for its position class at three positions. Two checks follow every
strict build, and a failure refuses the file: the strict decoder (`flow/sdecode.py`) must explain every set bit, and
the netlist decompiled from it (`flow/snetlist.py`) must be proven equivalent to Yosys's with Yosys's own equivalence
checker. Both use the same switch codes as the assembler, so they catch assembly errors, not a wrong code; the codes
themselves are tested by the Quartus comparisons and on the board.
Each kind of evidence and every trade-off is
recorded in [`docs/DECISIONS.md`](docs/DECISIONS.md), with how the established open toolchains (Project X-Ray,
Prjtrellis, IceStorm) handle the same question.

## Project background

The bitstream format isn't documented, so this project maps it from the outside and checks the models on the board.
It began as an extension of [14sea/Cyclone_CRAM_Mapper](https://github.com/14sea/Cyclone_CRAM_Mapper) (EP4CE6) and
uses its method: compile small designs with Quartus Prime Lite, compare the bitstreams, model what changes. It has
since grown into a separate toolchain for the Vidor's 10CL016; the upstream's EP4CE6 mapping remains the reference
for the smaller die.

**Goals so far:** (A) a Quartus-free blinky, reached 2026-11-25; (B) Verilog to a working bitstream without Quartus,
reached 2026-12-01; (C) full reliability without Quartus (certified by construction, validated against Quartus and on
the board, reproducible), reached and released as tag `goal-c` on 2026-12-11.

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
