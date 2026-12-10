# c10lp: an open toolchain for the Cyclone 10 LP on the Arduino MKR Vidor 4000

Turn Verilog into a working bitstream for the Intel/Altera Cyclone 10 LP 10CL016 on the Arduino MKR Vidor 4000, with
open tools only: Yosys, nextpnr and our own assembler. No Quartus is needed to build a design.

The bitstream format isn't documented, so this project maps it from the outside and checks the models on the board.
It began as an extension of [14sea/Cyclone_CRAM_Mapper](https://github.com/14sea/Cyclone_CRAM_Mapper) (EP4CE6) and
uses its method: compile small designs with Quartus Prime Lite, compare the bitstreams, model what changes. It has
since grown into a separate toolchain for the Vidor's 10CL016; the upstream's EP4CE6 mapping remains the reference
for the smaller die.

## At a glance

- **What works:** small designs from Verilog: LUT logic, registers with enable and clears, the board's inputs D1..D4
  and output D5, a ROM in block memory, an 8 × 8 multiply. Twelve designs have run on the board, among them a
  combination lock, counters, the ROM and the multiply.
- **How sure can you be that a bitstream is right?** That is the current goal. A file built without Quartus is
  checked in one of two ways:
  - **certified by construction** (strict mode): every bit comes from a proven rule or a switch we measured, so the
    file is right by construction, or it is refused. Three examples are certified so far (`pins`, `lock`,
    `cnt_en`), and Quartus, given the same placement and routing, builds bit-identical files;
  - **graded** (everything else): the evidence behind every routing hop is rated; good, but statistical.
  - Quartus remains an optional independent cross-check for any design.
- **Goals:** (A) a Quartus-free blinky, reached 2026-11-25; (B) Verilog → bitstream without Quartus, reached
  2026-12-01; **(C) full reliability without Quartus, about 40% done.** Details: [`STATUS.md`](STATUS.md).
- **Clean-room:** only Quartus's outputs from our own designs are used (bitstreams, timing reports, routing
  back-annotation, error messages). Quartus's binaries and device databases are never read. See "Legal notes".

## Quick start

You need Python 3.10+, Yosys, and nextpnr built with this project's `c10lp` uarch (`nextpnr/README.md`), and for
loading, the board with the test-bench sketch (see "Hardware").

```bash
git clone https://github.com/kalj/c10lp && cd c10lp
make baseline                               # the empty design the assembler starts from (generated; no Quartus)
nextpnr/build_chipdb.sh                     # nextpnr's chip database, built from our models (a few minutes)
make design V=examples/lock.v TOP=lock NOCHECK=1   # Yosys -> nextpnr -> our assembler -> out/ypnr_lock.rbf
openFPGALoader -c usb-blaster out/ypnr_lock.rbf    # load to SRAM (never to flash)
```

Without `NOCHECK=1`, `make design` also runs the Quartus cross-check and a safety gate, and its last line says
whether the file is safe to load.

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
--strict` checks every hop of the result against those measurements. Each kind of evidence and every trade-off is
recorded in [`docs/DECISIONS.md`](docs/DECISIONS.md), with how the established open toolchains (Project X-Ray,
Prjtrellis, IceStorm) handle the same question.

## Using the flow

```bash
make design V=path/to/my.v TOP=mymodule       # build, then Quartus cross-check and gate (needs Quartus)
make design V=path/to/my.v TOP=mymodule NOCHECK=1   # no Quartus at all; prints the graded verdict
make regress                                  # the examples against Quartus (all should pass)
```

- **Ports by name:** `K` = the 48 MHz clock, `A`..`D` = inputs D1..D4, `Q` = output D5.
- **Supported:** LUT logic; registers on `K` with clock enable, asynchronous and synchronous clear (not enable and
  synchronous clear in one LAB); small designs (tens of LEs); one ROM of up to 512 × 4 through a `$readmemh` array
  (`examples/rom.v`); an 8 × 8 unsigned multiply (`examples/mul.v`).
- **Not yet:** RAM, other multiplier shapes, other pins or clocks.
- **Examples:** `make npnr-pins`, `npnr-lock`, `npnr-cnt-en`, `npnr-cnt-clr`, `npnr-cnt-sclr`, `npnr-rom` (all
  tested on the board).
- **Graded reliability:** in the latest stress tests, 120/120 fresh small random designs and 23/30 bigger ones were
  bit-exact against Quartus's build of the same placement and routing on the first build.

### Strict mode (certified by construction)

Strict mode only uses switches measured on this chip (each code seen identically at its own position twice, or for
its position class at three positions) or proven rules; a file it certifies has every set bit accounted for, and
anything else is refused. Setup once (nextpnr pinned at c54af70 with `nextpnr/route-caps.patch`, see
[nextpnr/README.md](nextpnr/README.md)):

```bash
C10LP_STRICT=1 python3 nextpnr/c10lp_arch_gen.py ../nextpnr out/chipdb-strict.bba   # strict database (~4 min)
../nextpnr/build/bba/bbasm --l out/chipdb-strict.bba \
    ../nextpnr/build-strict/share/himbaechel/c10lp/chipdb-10CL016.bin               # (next to a copy of nextpnr)
C10LP_REGIONS=4,8,9,14 C10LP_STRICTPLACE=1 make design V=examples/lock.v TOP=lock STRICT=1 NOCHECK=1
```

`C10LP_REGIONS=4,8,9,14` is the measured area (X4-X9, Y8-Y14) and `C10LP_STRICTPLACE=1` the connectivity-aware placer
(each net's source LAB must reach its sinks over measured switches). A design whose clock enable can't reach the
area's LABs can be built with `C10LP_NO_ENA=1`: enables become logic (the register's LUT feeds back its output), and
that netlist is proven equivalent to the normal synthesis before anything else happens.

Each strict build prints, after the bitstream: "STRICT: certified by construction" (or the hops it can't certify),
the decode of the file (every set cell explained, no unknown bits) and the decompiled netlist's equivalence proof
against Yosys's. Validation (`mapping/strictval.py`, fresh random designs, each certificate cross-checked by Quartus
afterwards): small designs 95% certified, bigger ones (10-37 registers) 98%, 0 false certificates in ~800;
the composition test set (`mapping/c3set.py`) 17 / 17 exact; five strict-certified files passed on the board without
any Quartus comparison. `flow/clonetest.sh` rebuilds the examples in a fresh clone with Quartus unreachable and
compares them byte for byte with `data/examples_sha256.txt`.

## Status

- [`STATUS.md`](STATUS.md): the current state, the goal C criteria and milestones, what's running.
- [`RESEARCH_LOG.md`](RESEARCH_LOG.md): the chronological record of every campaign, result and decision.
- [`docs/DECISIONS.md`](docs/DECISIONS.md): the trade-offs behind certification and how to undo each.
- [`docs/RESULTS.md`](docs/RESULTS.md): the detailed mapping results (below).

## Detailed results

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

## Repository layout

| Directory | Contents |
|---|---|
| `flow/` | the open flow: design driver (`design.py`), assembler (`asm.py`), certification (`certify.py`), decoder (`decode.py`, in progress), Quartus cross-check (`ycheck.py`), regression (`regress.py`) |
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

## Reproducing

Quartus is only needed to re-derive the tables, not to use the flow. `corpus.json` lists every Quartus build behind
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
