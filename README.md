# c10lp: bitstream mapping for the Cyclone 10 LP 10CL016 (Arduino MKR Vidor 4000)

Black-box mapping of the 10CL016's configuration bitstream, extending
[14sea/Cyclone_CRAM_Mapper](https://github.com/14sea/Cyclone_CRAM_Mapper) (EP4CE6) to the chip on the
Arduino MKR Vidor 4000. The method is the same: compile tiny designs with Quartus Prime Lite, diff
the uncompressed RBFs, and model what changes. Nothing here reads Quartus binaries or databases (Quartus's text reports, e.g. timing reports,
are ordinary output and may be used).

**Status (2026-12-04): goals A and B reached; goal C (full reliability without Quartus) about 40% done, with the
first three designs certified by construction and confirmed bit for bit by Quartus.**
- **(A) A Quartus-free blinky** (2026-11-25): `make blinky` goes from Verilog to running silicon through our own
  packer, placer, router and assembler (`ynet.py`, `ypnr.py`, `router.py`, `asm.py`). D5 toggles at 2.8608 Hz
  against 48 MHz / 2²⁴ = 2.8610 Hz predicted.
- **(B) Small Verilog designs → Yosys → nextpnr → our assembler → a working bitstream, with no Quartus anywhere**
  (2026-12-01): `make baseline` generates the empty design the assembler starts from (rules plus a defaults table,
  byte-identical to Quartus's build), then `make design V=FILE TOP=MODULE` synthesises with Yosys, places and routes
  with nextpnr-himbaechel (a `c10lp` uarch whose database is built from our models) and assembles.
  - Supported: LUT logic, registers with clock enable and asynchronous / synchronous clear, inputs D1..D4, output
    D5, a ROM of up to 512 × 4 in an M9K (`$readmemh`), an 8 × 8 unsigned multiply in an embedded multiplier.
  - Twelve designs ran on the board, among them a combination lock (24/24 steps), the ROM (16/16 addresses) and the
    multiply (16/16).
  - Reliability: bit-exact against Quartus's build of the same placement and routing on the first build for 120/120
    fresh small random designs (3-8 registers) and 23/30 bigger ones (10-37 registers) in the latest runs.
- **Quartus's role now:** it was used to *derive* the tables (compiles of probe designs, timing reports, `.rcf` route
  files; see "Reproducing"), and it remains an optional cross-check: `make design` without `NOCHECK=1` builds the
  same netlist in Quartus with our placement and routing forced and must get the same file (except one RCF-mode
  bit), checks timing, and runs the safety gate.
- **(C) Full reliability without Quartus** (current goal): a file the flow certifies is correct by construction,
  every bit it sets either a proven rule or a measured switch code, never inferred from statistics; anything else is
  refused. Strict mode builds nextpnr's database from such switches only, so every route it finds is certifiable.
  - Three examples are strictly certified: `pins` (all four inputs and D5), `lock` (the combination lock) and
    `cnt_en` (a 24-bit counter with enable). Quartus, forced to the same placement and routing, builds bit-identical
    files (except the RCF-mode bit). The two counters with a clear don't route in strict mode yet.
  - Switch codes come from forced-route probes (the RCF oracle), from a peeling decoder over ~28,000 Quartus corpus
    builds, and, for the pin paths' long wires, from correlation over that corpus (Project X-Ray's method). Every
    trade-off (acceptance per position class, pooling, thresholds) is in [`docs/DECISIONS.md`](docs/DECISIONS.md),
    with how X-Ray, Trellis and IceStorm handle the same question.
  - Every strict certificate has been cross-checked with Quartus: 3 of 5 were bit-identical; the 2 that weren't
    exposed holes in the method (now closed). Criteria and milestones: `STATUS.md`.
- **Earlier results**, all still valid:
  - Die identity: the 10CL016 is the EP4CE15 die, the 10CL006 the EP4CE6 die.
  - The header checksum is decoded (the chip doesn't check it).
  - The LUT position model is checked at 400 random LEs on silicon.
  - M9K ROM/RAM contents, arithmetic mode, flip-flop controls and the I/O periphery format, plus
    offline maps of PLL counters, global clock selects and M9K/DSP mode bits.

`STATUS.md` has the current state and plan.
The chronological record, with every campaign, log file and decision, is in
[`RESEARCH_LOG.md`](RESEARCH_LOG.md). Discussion with the original mapper's author is in
[issue #3](https://github.com/14sea/Cyclone_CRAM_Mapper/issues/3).

## Repository layout

| Directory | Contents |
|---|---|
| `flow/` | the open flow: Yosys netlist reader and packer (`ynet.py`), place and route (`ypnr.py`, `router.py`), assembler (`asm.py`), baseline build, Quartus cross-check (`ycheck.py`) |
| `lib/` | shared library: bitstream geometry and CRCs, LUT position model, periphery, Quartus campaign driver (`xdev.py`), safety gate, board bench, routing tables and models, the RCF oracle (`rcfforce.py`) |
| `mapping/` | the mapping campaigns and solvers that produce the tables (corpus, exact hop solves, RCF-oracle maps) |
| `hwtests/` | board tests on the Vidor (each gate-checked; see "Safety rules used here") |
| `data/` | derived tables (`li_*.json`, `io_*.json`, `pll.json`, ...) and the corpus manifest; `data/predictions/` holds the committed blind-test predictions |
| `out/` | build cache, local only, except the derived tables the open flow reads |
| `templates/`, `examples/` | Verilog designs: Quartus-placed templates and example sources |
| `sketch/` | the VidorTestBench Arduino sketch |
| `docs/` | notes and the comments posted upstream, related work |

`selftest.py` (root) re-checks the established results. Scripts are run from the repo root, e.g.
`python3 lib/xdev.py ...`.

## Open flow (Verilog → bitstream)

```bash
make baseline        # once: generate the empty design the assembler starts from (models + defaults table; no Quartus)
make blinky          # Yosys -> ypnr.py (pack, place, route, assemble) -> out/ypnr_blink.rbf; no Quartus
make blinky-check    # cross-check: Quartus builds the same netlist with our placement and routing forced
                     # (RCF), then the two files are diffed
python3 flow/ycheck.py out/blink.json blink --timing   # the same, plus setup/hold slack at 48 MHz, every corner
python3 hwtests/blinktest.py --yosys   # board: gate check, all-zero control, load to SRAM, measure D5 against 2.861 Hz
```

The design is `examples/blink.v` (a 24-bit counter on the 48 MHz clock, bit 23 on D5). The derived tables the
flow reads ship in `out/`. `make baseline` generates the empty design from models (`mapping/basegen.py`) plus a
defaults table (`data/defaults_10cl016.json`) and checks it against the SHA-256 of Quartus Prime Lite 21.1.1's build.
Like Project Trellis's base configs and Project X-Ray's required features, the table lists the default bits the rules
don't explain yet (855 core cells, 2 to clear, the 19,068 set bits of the periphery frames) as positions of unknown
meaning; it shrinks as rules explain them. `make baseline-quartus` compiles the same file with Quartus instead. This
first flow (`make blinky`, our own placer) fills three fixed LABs (X8–X10, Y3); for anything else use nextpnr
(`make design`, below).

### Your own design (nextpnr)

```bash
nextpnr/build_chipdb.sh                       # once (and after model changes): the c10lp chip database for nextpnr
make design V=path/to/my.v TOP=mymodule       # Yosys -> nextpnr (c10lp uarch) -> asm.py -> out/ypnr_mymodule.rbf,
                                              # then the Quartus cross-check and the gate; the last line says whether
                                              # the file is safe to load
openFPGALoader -c usb-blaster out/ypnr_mymodule.rbf    # SRAM only
```

Ports by name: `K` = the 48 MHz clock (iCLK), `A`..`D` = inputs D1..D4, `Q` = output D5. Supported: LUT logic,
registers on `K` with clock enable, asynchronous and synchronous clear (not enable and synchronous clear in one LAB);
small designs (tens of LEs); one ROM of up to 512 words x 4 bits read through a `$readmemh` array (one M9K, data bits
0..3; see `examples/rom.v`, tested on the board); an 8 x 8 unsigned multiply in an embedded multiplier
(`examples/mul.v`, tested on the board). Not yet: RAM, other multiplier shapes, other pins or clocks. In the latest stress tests
120/120 fresh small random register networks and 23/30 bigger ones came out bit-exact against Quartus's build of the
same placement and routing on the first build. The cross-check (`flow/ycheck.py`) and the gate need Quartus; without
them (`make design ... NOCHECK=1`, no Quartus anywhere) the file is untested: `python3 flow/certify.py TOP` then
grades every routing hop by its evidence (in testing, not yet a guarantee). Named examples: `make npnr-pins`, `npnr-lock`, `npnr-cnt-en`, `npnr-cnt-clr`,
`npnr-cnt-sclr`, `npnr-rom` (all tested on the board).

### Certified without Quartus (strict mode, goal C, in progress)

```bash
C10LP_STRICT=1 python3 nextpnr/c10lp_arch_gen.py ../nextpnr out/chipdb-strict.bba   # strict database (~6 min),
../nextpnr/build/bba/bbasm --l out/chipdb-strict.bba \                               # into ../nextpnr/build-strict
    ../nextpnr/build-strict/share/himbaechel/c10lp/chipdb-10CL016.bin               # (a copy of the nextpnr binary)
C10LP_REGIONS=15,13,16,14 make design V=examples/lock.v TOP=lock STRICT=1 NOCHECK=1   # ends with the verdict:
                                              # "STRICT: certified by construction" or the hops it can't certify
python3 flow/certify.py --strict lock         # the source of every hop: proven rule or measured switch
```

Strict mode only uses switches whose codes are measured or proven, so placement matters: `mapping/regionscore.py`
ranks small regions by how many of their LAB-to-LAB connections are certifiable, and `mapping/strictsearch.py` tries a
design in them (`--scored`). Certified so far: `pins` (region 19,13,20,14), `lock` (15,13,16,14), `cnt_en`
(5,13,6,14). A certificate is the claim; the Quartus cross-check (`make design` without `NOCHECK=1`) remains the
independent test of it.

## Quick start

```bash
git clone https://github.com/14sea/Cyclone_CRAM_Mapper      # golden files for the control
git clone https://github.com/kalj/c10lp && cd c10lp
python3 selftest.py                    # re-checks every result from cached builds (SKIPs without them)
python3 mapping/corpus.py build --jobs 6       # rebuild the Quartus corpus (see "Reproducing"; not needed for the flow)
```

Write a LUT at any LE (after one mask-0000 and one 0x008A probe build there):
```bash
python3 lib/xdev.py build --device c10_016 --design lut:0000 --design lut:008A --loc 30,20,12 --no-control
python3 lib/lutpatch.py write --device c10_016 --loc 30,20,12 --model --mask 8888 -o x.rbf
```

From Verilog (ports A, B, C, D → Q; registers clocked by B):
```bash
python3 flow/v2bit.py init  examples/cnt4rom.v mydesign        # Yosys + one Quartus placement (2 compiles)
python3 flow/v2bit.py write edited.v mydesign -o x.rbf          # no Quartus, if the netlist shape is unchanged
python3 flow/v2bit.py board edited.v mydesign x.rbf             # load to SRAM and check against a simulation
```

## Results

### Die identity and geometry

- **Control:** the repo's own `build_d1_golden.py` design (X10Y2N0, masks 0000/DEAD) rebuilt with
  Quartus 21.1.1 is **byte-identical** to its 21.1.0 goldens. The two versions can be mixed.
- **Geometry:** 10CL016 RBF = 510,856 B = 32 + 2003 × 255 + 59. CRC-16/0x8005 (reflected), init
  0xFE54, over frames 37..2002; frames 0..36 are periphery. EP4CE6: 368,011 B, 1752 × 210,
  CRC frames 25..1751.
- **Same die:** 10CL006 ≡ EP4CE6 and 10CL016 ≡ EP4CE15 (F17 and U14 packages). Each pair differs only
  in ~314 header/periphery bytes, plus a fixed set of 12 CRAM bits that is the same for every design.
  The LUT cells are identical. `openFPGALoader --detect` names the part "EP3C16/EP4CE15/10CL016".
  So all of the repo's EP4CE6 results apply to 10CL006/10CL010 boards unchanged.
- **LAB grid:** LAB columns X = 1..40 except 13, 25 (M9K) and 18, 34 (18×18 multipliers), with
  rows Y = 1..28 and a hole at X1..9 × Y15..19. That is 963 LABs = 15,408 LEs, the datasheet
  count.

### Header checksum

Bytes the repo treats as opaque. These rules hold on every RBF here (5,000+, both dies):
- bit 0 of bytes 0x29..0x48 holds a 32-bit value V, LSB first;
- bytes 0x49..0x4A = CRC-16/0x8005, init 0xFFFF, little-endian, over bytes 33..0x48;
- **10CL016:** V = constant + Σ over set data bits in frames 37..2002 (excluding CRC bytes) of
  `2^((2·L − frame) mod 8)`, with `L = byte + PLANE_START[bit]` (bit 7→0, 6→251, 5→502, 4→753, 3→1005,
  2→1257, 1→1509, 0→1761). `lutpos.header_weight`; the constant is 133,509 for the Vidor project
  settings;
- **EP4CE6:** each set data bit in frames 25..1751 adds `2^((byte + s[bit] − frame) mod 8)`, with
  s = bit for bits 0..6 and 0 for bit 7. There is one constant per project setup (26,084 for all 58 repo
  goldens).

The 10CL016 **doesn't check V** on silicon. Patched files load fine with a stale header.
`--fix-header` makes them byte-identical to Quartus anyway.

### I/O periphery (offline, `io:` design, `periph.py`)

Frames 1..36 hold the I/O configuration. They form one byte stream of 9 logical 255-byte frames,
with every byte stored 4 times in a row, and each logical frame ends in the same CRC-16 as the core
frames (414/414 checked). In the header sum, a logical bit (frame k, byte p, plane b) weighs
2^((p + 4k + c_b) mod 8), with one offset c_b per plane, fitted on all 138 legal input pins. With that, `periph.py` rebuilds all 15 Quartus I/O variants from one base
byte for byte. Each variant changes one setting:

- pull-up and bus hold: one bit each per pin, adjacent bytes;
- drive strength and I/O standard: a few bits per output pin;
- minimum current is the same as 4 mA, and 8 mA is the LVTTL default.

The `vidorlo` hardware files differ from `vidor` only in Q's 6 drive-strength bits (11/11 build pairs). The weak pull-up is one
bit per pin, located for all 138 pins Quartus accepts as inputs here (`io_pullup.json`), and toggled
byte-identical to Quartus both ways at every pin. The other settings sit at fixed offsets from it
(`io_tile.json`): bus hold at −1, open drain at −4, output enable from the core at +1 (9/9 pins each), and
the 8 → 4 mA drive change at +5..+17 bytes, which predicts
137/137 output pins. The periphery stream uses bytes 1..252 of each logical frame and then continues in
the next frame.

`periph.py set IN.rbf OUT.rbf PIN pullup=0/1 bushold=0/1 drive=4/8 opendrain=0/1` writes these settings
without Quartus. It is byte-identical to Quartus in every case checked: pull-up 138/138 pins, drive
137/137 both ways, open drain 8/8, and bus hold on 3 pins. Bus hold patched onto D1..D4 behaves as predicted on silicon
(`newclass_test.py`); `gate.py` allows only declared periphery bits.

### LUT position model (`lutpos.py`)

- **Layout:** a LUT is 8 consecutive frames × 2 adjacent bytes × 1 bit, XOR-linear in the mask.
  The frame base steps 35 per LAB column, with gaps at the memory/multiplier columns.
- **Y and N:** Y moves (byte, bit) in 70-byte steps down the frame, wrapping into the next bit
  plane. N shifts the byte pair by −2 within an LE pair, by −8 per pair, and by an extra −6 after LE
  7. Odd LEs swap the two bytes.
- **Byte wrap:** bytes 0 and 1 of a frame hold no LUT bits. A cell whose byte falls below 2 wraps
  to the top of the frame, one bit plane up (+251 for planes ≥ 5, else +252), per byte.
- **Input order:** the minterm order follows the LE's *physical* inputs, and Quartus picks the input
  order per placement (20 different orders seen). Symmetric masks can be written from the mask-0000
  build alone. Asymmetric masks need one probe compile with mask **0x008A** (minterms a, a&b, a&b&c),
  which identifies the order.
- **Accuracy:** the model explains **719/719 LUT builds at 556 LEs**. `lutpatch.py --model
  --fix-header` output is byte-identical to Quartus for 149 builds, including random asymmetric masks
  at LEs the model had never seen.

### Templates and patching

- **`multipatch.py`:** rewrites every LUT of a fixed multi-LUT template (5 LUTs across the die) from
  an all-0000 build plus an all-0x008A probe. It reproduces Quartus byte for byte (3/3 random mask
  sets).
- **`tpatch.py`:** works with any netlist of `cyclone10lp_lcell_comb` instances plus registers
  (`templates/NAME/top.v`). Quartus places it once, `quartus_cdb --back_annotate=lc` pins every cell
  (`locs.qsf`, committed), and one pinned base build is all that's needed. Lessons:
  - the base uses the masks written in `top.v`. An all-0000 base lets Quartus optimise away
    feedback registers;
  - in dense templates Quartus re-orders LUT inputs **and** re-routes for every mask set, so a probe
    build isn't routing-identical to the base. `tpatch.py` therefore reads each LUT's input order
    from the base build itself, which needs asymmetric placeholder masks
    (`lutpos.unique_perm_mask`). Patched files keep the base's routing. Quartus's own builds of
    other mask sets can't be compared byte for byte, so correctness is shown on silicon.
- **`v2bit.py`:** Verilog → Yosys (`synth -flatten; abc -lut 4`) → LUT4/flip-flop netlist → tpatch
  template → bitstream.
  - **Edits:** `write` accepts an edited design if its netlist matches the template up to relabelled
    nets, register order and LUT input order (a small isomorphism search). It also accepts up to 2 LUT
    inputs with a different source when the direct-rewire rule allows it (see below).
  - **Refusals:** otherwise `write` refuses with the reason. Typical causes are a different compare
    constant, or a table that ignores some state bits.
  - **Template details:** unused LUT inputs get masks that ignore them (an undriven input reads 1),
    and registers are `(* noprune *)` because Quartus drops registers that nothing reads.

### Silicon validation

All on the Vidor, SRAM loads over Arduino's USBBlaster library, D5 at minimum drive strength, with
the SAMD21 test bench driving D1..D4 and reading D5 (see "Hardware"). Every file passed `gate.py`
before loading. Every run reloaded a Quartus all-zero control that had to hold D5 low.

| Test | Script | Result |
|---|---|---|
| Patched LUT, stale header; LUT placed purely by the model | `hwtest.py` | 4/4 (manual), 7/7 files × 16 combinations (auto) |
| Random LEs, random asymmetric masks written by the model | `silicon_sweep.py` | **400/400 LEs**, 6,400 readings, each loaded 3× (~1,160 loads) |
| 5-LUT design across the die (at-least-two, parity) | `hwtest.py tree` | 2/2, 16/16 each |
| LUT → register with feedback (toggle, DFF, set/reset, majority) | `regtest.py` | 12/12, 40 clocked steps each |
| 8-state machines (`templates/fsm3`) | `fsmtest.py` | 6/6, 60 steps |
| 8-bit machines across 2 LABs (`templates/cnt8`) | `cnt8test.py` | 6/6, 80 steps |
| 32-bit machines, 43 LUTs, 4 LABs (`templates/ring32`) | `ring32test.py` | 5/5, 100 steps |
| 24-bit counter on the 48 MHz clock (`templates/div24`, incl. a mod-3 variant) | `div24test.py` | 6/6 at the predicted frequency (setup slack 16.8 ns) |
| Verilog designs and edits (`examples/`) | `v2bit.py board` | 5/5, plus 4/4 rewired edits and 2 unedited bases |
| Single-input routing rewires (rule-based, blind) | `blindtest.py` | **40/40 predictions right** at 4 LABs and 4 dst slots |
| M9K ROM contents written without Quartus (random, count pattern) | `m9ktest.py` | 3/3 incl. Quartus control, 2,080 readings each |
| M9K layouts 36×256, 1×8192, 2×4096, 9×1024 (model-written random contents) | `m9ktest2.py` | 5/5 incl. Quartus control, up to 2,048 steps |
| ROM edits from Verilog (`examples/romseq.v`, edited hex) | `v2bit.py board` | 3/3 |
| M9K RAM: patched initial contents, then writes by the design | `ramtest.py` | 3/3 passes × 512 words |
| I/O: bus hold patched onto each of D1..D4 (`periph.py`) | `newclass_test.py` A | 5/5 files |
| PLL: patched M / C0 counters incl. odd count, measured frequency | `newclass_test.py` B | 7/7 files (within 0.1 %) |
| LE output select: comb/reg bit flipped on both outputs | `newclass_test.py` C | 3/3 files, 79/79 readings each |
| FF sync clear / sync load / async clear enables patched (incl. K = 0) | `ffctl_test.py` | 12/12 files, 80/80 readings each |
| Arithmetic LE sum c-input select patched (blind) | `ffctl_test.py` + blind run | 3/3 files, 360/360 readings |
| Combined: ROM contents + LUT + PLL counter + bus hold patched into one Quartus build | `demo_patch.py` | as predicted (128/128 ROM/LUT readings, 24 MHz, bus hold) |
| Neighbour-LAB link switched to another source LE (dst code + source output select + driver bits) | `pending_test.py` N | 16/16 |
| Row clock select patched (row 7 moved to the 48 MHz global) | `pending_test.py` G | 47.96 MHz as predicted (after a fix: first attempt missed one select bit) |
| M9K width code ×18 → ×9 | `pending_test.py` M | 64/64 words, reads word 2a+1 (exploratory, 1 of 4 hypotheses) |
| M9K RAM-mode bits set to ROM values: design writes ignored | `dspram_test.py` R | 2/2 files, 3 × 512 words each |
| Multiplier 9×9 bit: product splits into two 9×9 | `dspram_test.py` D | 80/80 clocks |
| Multiplier register bits | `dspram_test.py` D | not confirmed: output stuck at 0 (registers not clocked or held clear) |
| Arithmetic-mode LUT, sum path (random masks) | `arithtest.py` | 4/4 |
| Chain-start carry function, all 16 2-input functions | `carrytest.py` | 16/16 |
| Two-stage carry chain (random chain-start and middle carry functions) | `carrytest.py chain3` | 12/12 |
| Arithmetic LE using sum and carry (unified model) | `carrytest.py both` | 12/12 |
| Carry-chain counter rewritten (up, down, 4 random machines), 3 LABs | `cnt4ctest.py` | 18/18 |

In the clocked tests, offline mutation tests show that wrong LUT input orders would have been caught
(507/518 and 650/656). The measured 48 MHz frequencies are all 0.085% low, so the SAMD21's clock is
about 47.96 MHz.

### Routing inside a LAB

- **LUT-input select table (`mux4map.py`, `li_local_table.json`).** Four sources at known slots drive
  a LUT's four inputs, and the LUT's asymmetric mask reveals which physical input each landed on.
  Reading the select bits directly (bytes 0..3 of the dst LE, frames −12..−2 before its LUT; odd LEs
  map column c → 3−c) gives:
  - one 58-entry (physical input, source slot) table that doesn't depend on the dst slot;
  - **1,276/1,276** held-out builds predicted exactly, and **80/80 on the EP4CE6** (with inputs 0/1
    relabelled), so this is the same on both dies;
  - on Quartus's own routing of the templates, it predicts 157/166 inputs fed from another LE of the
    LAB. Inputs from the LE's own register use the internal feedback path;
  - the structure is two-level: a group select in frames −12..−4 plus a select in frame −3.
- **Direct inputs (`sharemap.py`, `lirule.py`, `li_direct.json`).** Quartus only ever shares a source
  between one fixed pair of inputs, so each LE's local line reaches exactly two of a LUT's inputs
  directly:

  | source slot N | direct physical inputs |
  |---|---|
  | 4, 8, 14 | 0, 2 |
  | 22, 26, 30 | 0, 3 |
  | 0, 2, 16, 18, 20, 24, 28 | 1, 2 |
  | 6, 10, 12 | 1, 3 |

  Other connections use a second path set up on the source LE's side. Rewriting only the dst's select
  bits makes input p read source s **iff p is a direct input of s and s's local line is driven** (the
  input already reading s does so directly). Otherwise the input reads an undriven line, which shows
  up as a constant.
- **Silicon (`rewire.py`):** the rule explains all 49 rewire outcomes it was derived from. Then
  it predicted **19/19** (`blind_predictions.json`) and **21/21** (`blind_predictions_2.json`, three
  more LABs and dst slots), each time with the predictions committed before any load.
- **Second path, offline only (`secondpath.py`, `li_second_path_pairs.json`).** When an LE output
  reaches a non-direct input, the *source* LE gets its output-select bit at frame +8 and a 2-bit line
  select, which depends on which input reads it (18 (input, source) signatures, the same at two
  LABs). Dst-only rewires to a source whose second path was already on: 4/6, both failures explained
  by the per-input line. Switching on source-side drivers on silicon was deliberately **not** done:
  a driver onto a block-wide line could fight another driver.
- **Across dies (`tilecmp.py`):** in LAB-relative coordinates the deterministic intra-LAB routing
  bits are identical on the EP4CE6 and the 10CL016. Inter-LAB routes can't be decoded with loosely
  constrained designs, because Quartus picks different wires for the same source position
  (`mux4xmap.py`).

### The repo's "canon cells" (EP4CE6, `ce6probe.py`)

The repo needs per-position "canon cell" tables for asymmetric masks. Its golden design has no
`dont_touch`:
- **Constant masks have no LUT.** Masks 0000/FFFF have no LUT and no input routing at all.
- **The canon cells are input routing.** Every other mask adds its input routing (identical for 6996
  and DEAD at all 14 positions).
- **The input order is chosen per mask.** That's why a position-keyed σ⁻¹ table only works for
  symmetric masks.

With `dont_touch("on")` plus one 0x008A probe, 4444/DEAD/6996 written with the repo's own cell
addresses are **byte-identical to Quartus at 42/42** positions/masks.

### M9K memory contents (`m9kpatch.py`)

Design `rom:SITE:SPEC` (`xdev.py`): a 9-bit counter addresses a 9×512 altsyncram ROM pinned to an M9K
site, and D5 shows q[0..3]. Each stored bit is one CRAM cell:
- frame = F[X] + word // 2, with F = 517 for column X13 and 1185 for X25;
- byte = ROW[Y].byte − 14 − word % 2 − 2·bit, plane = ROW[Y].plane (the LAB row table of `lutpos.py`),
  with the same per-byte wrap as LUT cells;
- Quartus only stores bits the design reads;
- header sum: M9K bits weigh 2^((2L + frame + 7) mod 8), the frame with the opposite sign to LAB bits.

**63/63 ROM builds byte-identical to Quartus** (single-bit probes and random 512-word contents at 16
sites in both columns, 4 held out).

**All M9K layouts** (`rom2:` design, D5 = parity of all bits): an M9K is 256 rows (frames) × 36 bit
positions, and each layout interleaves (word, bit) into (row, position) (`m9kpatch.LAYOUTS`: 36×256,
18×512, 9×512, 9×1024, 4×2048, 2×4096, 1×8192). 113/113 probe and random-content builds are
byte-identical, plus all 7 layouts at a held-out site in the other memory column (7/7). On silicon (`m9ktest.py`), random contents and a count pattern
written only by `m9kpatch.py` read back correctly over 520 clocked steps each.

### Flip-flop controls (offline, `ffe2:` design, `ff_control.json`)

Each register has three control bits in its LAB, in its LE's byte column:

- **Sync enable** (frame +11): the same bit serves sync clear and sync load, and LAB-wide bits choose
  which. It is additive over all 16 combinations of 4 registers and identical at 3 LABs.
- **Async-clear enable** (frame +10): additive, identical at 2 LABs.
- **Pair select** (frame +11, in the async-clear byte columns): picks one of the LAB's two {clock,
  clock-enable} pairs. A different clock or a different enable flips the same bit. Quartus always
  keeps the lowest register of each 4-LE group on pair 0, so 4 of the 16 select bits are predicted
  rather than observed.

A blind test at 3 new LABs predicted 16/18 cases. The 2 misses were byte-wrap cases, and a wrap rule
fitted afterwards makes it 18/18. Routing a signal onto the LAB-wide lines is not mapped, and nothing
here has been tested on silicon.

### LAB control lines and LE outputs (offline, `ffc:` / `oreg:` designs)

- **LAB-wide control bits** (`ff_control.json` → `lab_wide`). A few bits are identical at 5 LABs
  whenever a signal drives sclr, aclr or the enable of pair 0, when the registers split over both
  pairs, or when the clock changes. The other bits per LAB are the routing of the signal onto the
  control line.
- **Control-line mux from local LEs** (`li_control.json`). With the control coming from an LE in
  the same LAB, sclr and enable share one slot-dependent code (identical at 2 LABs for 9/11 slots).
  The one bit where they differ follows the LUT-input direct rule: input 0 vs input 1 reach, 9/9.
- **Comb vs registered output** (`le_output_select.json`). Each LE has two local outputs, the
  direct line and the second path. Each has one select bit in the LE's plane: frame +9 for the
  direct line, frame +8 for the second path, with 1 = combinational. Swapping the two outputs flips
  exactly those 2 bits at all 13 slots measured, at 2 LABs, and with both outputs registered both
  bits are 0.

### Embedded multipliers (offline, `mul:` design)

The multiplier column is X18. Signed vs unsigned is one bit per operand, in frame 940 at the row's LUT
byte −29 and −31, same plane (`dsp.json`; fitted at 3 rows, 8/8 blind at 8 more). The 9×9 bit (splits the
product into two 9×9) is confirmed on silicon. Register and mixed-width candidates are identical at two
sites, but the register bits alone left the output stuck at 0 on silicon (`dsp.json` → `mode_candidates`).

### PLL counters (offline, `pll:` design, `pll.json`)

PLL_1's settings are in periphery logical frames 0 and 1. Its seven counters (N, M, C0..C4) are
18-byte blocks, each an 8-bit low-time count, an odd flag, an 8-bit high-time count and a bypass
flag (which also gives the duty cycle). Phase shift is a 3-bit VCO tap plus an initial count in
logical frame 1. f_VCO = 48 MHz · M / N, and each output is f_VCO / Ck. That reproduces all 46
single-output builds (ratios 1/2 to 20, N = 1..3) and the output sets of 3 five-output builds.
Labelled with the fitter report: the loop-filter resistance is a 5-bit field and one bit is the VCO
post-scale; the charge pump and loop capacitance never varied, so they are not decoded.

### Global clocks (offline, `gclk:` design, `gclk.json`)

With 4 registers clocked from each of the 16 dedicated clock pins at 3 LABs, 59 bits change, and none
of them is in the LAB's control column. 40 bits are global: identical at all 3 LABs, in per-side
frame groups, with the pins grouping by side (4 per side). 19 are regional: they move with the LAB
to a spine frame pair (487–488 for X10Y10, 1592–1594 for X22Y8 and X30Y20). They form a one-cold
GCLK select, a one-hot side select and 3 index bits. Meanings are inferred. A sweep over 94 LABs gives
a model: 2 quadrant bits (left/right × top/bottom), plus a 4-bit row clock select in one of 4 spine
frames, at the LAB row's LUT byte −62. It fits 93/94 LABs; row 14 is an observed exception. On silicon,
copying a row's full select pattern (offsets −1..+8, including +7, which the first model missed) moves a
row's registers onto another global clock.

### Neighbour-LAB links (offline, `xr:` design, `li_neighbour.json`)

A net from an LE to an LE in the adjacent LAB (dx = ±1, same row) sets dst-side select bits in the
same LUT-input mux as local lines. The code depends only on direction and source slot: identical at
2 LAB pairs and 6 dst slots for all 16 source slots, in both directions, and predicted 94/96
blind codes at 3 new LABs. At dx = 2 Quartus picks
general routing and the code varies. On the source side, the LE drives the link from one of its two general outputs (fixed per
direction and slot), plus 1–2 driver bits in the routing frames between LAB columns (set as predicted
in 92/93 builds at 3 other LABs). Nothing here has been tested on silicon. Vertical neighbours (dy = ±1) have no fixed code: Quartus routes them per build
over general wires.

### M9K port-A width (offline, `m9k_mode.json`)

A one-hot code in the three frames just before the block selects ×1, ×2, ×4, ×9 or ×18; ×36 sets none
of them, and 9×512 uses the ×18 code (as its content layout does). It is identical at two sites and was
predicted 14/14 blind at two more. RAM mode: 3 bits just before the block (identical at 3 sites, confirmed on silicon:
with them at their ROM values the design's writes are ignored; `m9k_mode.json`).

### M9K RAM (`ram:` design, `ramtest.py`)

The initial contents of a single-port M9K RAM use exactly the ROM encoding (5/5 builds
byte-identical, random contents included; as with ROMs, only bits the design reads are stored). On
silicon, random initial contents written by `m9kpatch.py` read back correctly over all 512 words. The
design then overwrote every word through its own write port and read the new contents back
correctly.

### Arithmetic mode (`templates/arith2`, `arith3`, `arith3b`; `arithtest.py`, `carrytest.py`)

One model covers every arithmetic-mode LE seen, on silicon:
- the LE stores its full 16-bit mask M in its LUT cells, with the carry-in in place of input c;
- **sum = M[a + 2b + 4·cin + 8·d]**;
- **carry-out = M[a + 2b + 4·cin]**, the d = 0 half of the mask, whatever d is.

Quartus stores less when it can:
- if the sum is unused, it stores only the d = 0 half. Bit j = a + 2b + 4cin then sits in physical
  cell 4(j mod 4) + j div 4 (20/20 builds);
- at a chain start (no carry in, cin = 0) it repeats that half across cin: f(k) = 1 for k = a + 2b sets
  cells 4k and 4k+1 (20/20 builds). The base build doesn't reveal a chain start's input order the
  usual way, so `tpatch.Template(..., partial=True)` keeps it fixed and its carry function is written
  directly.

On silicon (LUT-only patches on Quartus templates):
- sum path 4/4 (`arithtest.py`);
- all 16 chain-start carry functions 16/16 (`carrytest.py`);
- two-stage chains with random carry functions 12/12 (`carrytest.py chain3`);
- an LE using both outputs, sum and carry readouts for 6 random masks, 12/12 (`carrytest.py both`);
- **a carry-chain counter** (`templates/cnt4c`, `cnt4ctest.py`): the model predicts Quartus's standard
  counter masks (LSB 0x6688, bit i 0x5AA0; datad must be 1 so the sum reads the upper half). Up, down
  (6644/5A50) and 4 random machines, chain start included: 6/6 correct over 60 clocked steps, at
  each of three LABs (X3Y1, X22Y12, X30Y20; 18/18).

**Sum c-input select:** one bit per LE, in frame (LUT frame 0 − 1) at the LE's low byte (+1 for odd
slots), LUT plane. 0 means the sum's LUT c-input comes from the carry-in (cin); 1 means datac, which
reads 1 when unconnected. The carry-out keeps using the real carry-in either way. This was first read as
a carry-in cut, which silicon disproved. The model fitted afterwards then predicted 3/3 new patched
counters blind (360/360 readings, `ffctl_test.py`). A second bit, in the pair partner's column of the same frame, is
the other half of a 2-bit select: carry-in only when both are 0 (fitted on silicon afterwards, 4 patched files). It is 0 in 23/23 arithmetic LEs with a carry input, and 1 in
9/9 chain starts and 573/575 plain LEs (the 2 exceptions are a byte-wrap LE). Not written on silicon:
it is a non-LUT configuration bit. Not mapped: other arithmetic-mode bits, and the physical input order
at other placements.

### ROMs in Verilog designs (`v2bit.py`)

Instantiate `m9k_rom #(.W(w), .D(d), .INIT("file.hex")) rom (.clk(B), .addr(a), .q(q))` (synchronous
address, unregistered q, one hex word per line). `v2bit.py init` turns it into an M9K `altsyncram`
with the design's contents and records the M9K site. `write` rewrites changed contents with
`m9kpatch.py`; only q bits the design reads are stored. For `examples/romseq.v` with two edited hex
files, the ROM part matched Quartus's build of the edited MIF bit for bit (1,101/1,101 and
1,024/1,024 bits), and both edits are correct on silicon. An M9K's output before its first clock edge
isn't defined, so the simulator check skips that one reading.

### Flip-flops (pilot)

- **Placement:** `FF_X{x}_Y{y}_N{odd}` placement works on Quartus Lite 21.1.1.
- **Bypass bit:** in frame (LUT base + 11), byte lo / lo+1 for even / odd LEs, the LUT's bit. It is
  set iff the register's D bypasses the LUT (72/72 builds).
- **Output select:** same frame, byte lo+3 / lo−2. It selects the register for one LE output path
  (71/72 builds; the exception uses the other output path).
- **Power-up high** has no per-LE bit: Quartus uses NOT-gate push-back.
- **Enable and sync clear** are LAB-wide control signals, not separated yet.

## Combined demo

`demo_patch.py` takes one Quartus-placed design (design `demo:X13_Y15`: a ROM stepped from the header, a
PLL from the Vidor's 48 MHz clock, and one LUT choosing what reaches D5). It rewrites the ROM contents,
that LUT's logic, the PLL's output divider and an input pin's bus hold, without Quartus, into one
gate-checked file. On the board it behaves as predicted.

## Tools

| Area | Files |
|---|---|
| Core | `rbfgeom.py` (frame size, CRC init and CRC frames inferred from any RBF), `xdev.py` (Quartus campaign driver and design generator: `parts`, `plan`, `build`, `sweep`, `report`), `lutpos.py` (position model, `--check`), `lutpatch.py` (LUT codec, `--model`, `--fix-header`), `gate.py` (pre-load safety gate), `selftest.py` (26 checks, no Quartus), `corpus.py` + `corpus.json` (rebuild and verify every build) |
| Templates | `multipatch.py`, `tpatch.py`, `templates/` (`top.v`, `locs.qsf`, `extra.qsf`), `v2bit.py`, `examples/` |
| I/O | `periph.py` (periphery format, I/O settings), `io:` designs in `xdev.py` |
| Memory | `m9kpatch.py` (M9K ROM/RAM contents, all layouts), `m9ktest.py`, `m9ktest2.py`, `ramtest.py` (silicon tests) |
| Arithmetic | `templates/arith2`, `arith3`, `arith3b`, `cnt4c`; `arithtest.py`, `carrytest.py`, `cnt4ctest.py` |
| Hardware | `sketch/VidorTestBench` (USBBlaster + serial test bench), `hwtest.py`, `silicon_sweep.py`, `regtest.py`, `fsmtest.py`, `cnt8test.py`, `div24test.py`, `ring32test.py`, `vidor_pack.py` (Arduino flash-route packing; logic only) |
| Routing | `muxmap.py`, `muxmap1.py`, `mux4map.py`, `mux4xmap.py`, `mux1cmap.py`, `limcheck.py`, `sharemap.py`, `lirule.py`, `rewire.py`, `blindtest.py`, `secondpath.py`, `secondtest.py`, `tilecmp.py` |
| Data | `li_local_table.json`, `li_direct.json`, `li_lone_pairs.json`, `li_single.json`, `li_second_path*.json`, `li_neighbour.json`, `li_control.json`, `gclk.json`, `io_*.json`, `ff_control.json`, `le_output_select.json`, `blind_predictions*.json` |
| EP4CE6 / repo | `ce6probe.py` |
| Upstream | `UPSTREAM_ISSUE.md`, `UPSTREAM_COMMENT_1.md`, `UPSTREAM_COMMENT_2.md`, `UPSTREAM_COMMENT_3.md` (texts as posted on #3) |

Python 3.10+, standard library only. `yosys` is needed for `v2bit.py`. `QUARTUS_BIN` defaults to
`~/intelFPGA_lite/21.1/quartus/bin`.

## Hardware

### Loading bitstreams

The SAMD21 is wired to the FPGA's JTAG pins.
1. Install the SAMD core and the USBBlaster library:
   `arduino-cli core install arduino:samd && arduino-cli lib install USBBlaster`.
2. Upload the test bench, which is the USBBlaster example plus a serial command set:
   `arduino-cli compile -u -p /dev/ttyACM0 -b arduino:samd:mkrvidor4000 sketch/VidorTestBench`.
   It enumerates as `09fb:6001` (needs a udev rule) plus a CDC serial port.
3. Check: `openFPGALoader -c usb-blaster --detect` should report IDCODE `0x020f20dd`.
4. Load to **SRAM only**: `openFPGALoader -c usb-blaster file.rbf`. Never use `-f` (flash).
   Power-cycling restores the Arduino image.

Arduino's flash route (persistent demos only) embeds the bit-reversed bitstream in a sketch. See
`vidor_pack.py`, and run `--check-ttf` against one Quartus build first.

### Test bench

`hwtest.py --auto` and the other test scripts use the sketch's serial commands. The SAMD21 drives
D1..D4 and reads D5:
- D5 is never driven by the SAMD21.
- D1..D4 are driven only between a successful load and the next load. They are inputs while
  loading and after power-up.
- Every reading checks the D1..D4 readback. A mismatch (another driver on a pin) disarms the bench
  and stops the run.
- Nothing may be connected to the header during automatic runs.

Without the sketch, `python3 lib/hwtest.py` asks for meter readings (D5 to GND via ≥330 Ω or a
meter; jumpers from D1/D2 to GND).

### Safety rules used here

- SRAM loads only. Only the VidorTestBench sketch.
- Every file passes `gate.py`: it may differ from its Quartus base only in declared LUT cells, frame
  CRCs and the header sum/CRC. Approved exceptions add exactly the declared select bits
  (`rewire.py`, `v2bit.py` rewires; `m9ktest.py`: exactly the model's M9K content cells).
- Header pins D1..D5 only, with D5 at minimum drive (pin variant `vidorlo`). The 48 MHz clock input
  (iCLK, PIN_E2) is read only.
- Stop on a failed load, a readback mismatch, or an all-zero control not holding D5 low.
- Don't compile while the board is in use. One JTAG load failed at load average ~16, against 0
  failures in ~1,150 loads on an idle machine.

### Hazards

- **Every MKR header pin is also a SAMD21 GPIO.** D1..D5 = PIN_N3/P3/R3/T3/T2, checked against Arduino's
  `VidorFPGA/constraints/MKRVIDOR4000/vidor_s_pins.qsf`. Unused FPGA pins are tri-stated with weak
  pull-ups. Don't drive other Vidor pins (HDMI, SDRAM, flash, NINA, SAM_INT) without checking what's
  on the other end.
- **Hand-made routing can make two drivers fight.** The repo saw driver contention and protective
  resets. Only dst-side LUT-input select rewrites allowed by the direct-rewire rule have been loaded
  here. Source-side drivers have not.

## Reproducing

`corpus.json` lists every Quartus build behind the results (device, design, LE, pin variant) with
the SHA-256 Quartus produced here. RBF/SOF files aren't committed.

You need Quartus Prime Lite 21.1 with Cyclone IV E and Cyclone 10 LP (21.1.1 Build 850 was used),
Python 3.10+, `yosys` for `v2bit.py`, and Cyclone_CRAM_Mapper cloned next to this repo.

```bash
python3 mapping/corpus.py plan --jobs 6      # 7,588 compiles: ~3.9 h at 6 parallel (~12 h at 2)
python3 mapping/corpus.py build --jobs 6     # --only PREFIX for a subset
python3 mapping/corpus.py verify             # expect 7588 identical
python3 mapping/corpus.py derived            # hardware-test files (out/lo_*, sweep, reg, fsm, cnt8, div24, ring32)
python3 selftest.py                  # expect 26 PASS
```

Builds recompiled from scratch matched `corpus.json` byte for byte. Quartus is deterministic for
these settings. With another Quartus version, `verify` lists what differs, and the control check in
`selftest.py` says whether it matters.

On the board (test bench uploaded, header free):
```bash
python3 lib/hwtest.py --auto all                            # ~1 min
python3 hwtests/silicon_sweep.py board                          # 100 LEs, ~13 min
python3 hwtests/regtest.py write && python3 hwtests/regtest.py board    # ~2 min
python3 hwtests/fsmtest.py write && python3 hwtests/fsmtest.py board    # ~1 min
python3 hwtests/blindtest.py board                              # rewires, ~5 min
```

## Legal notes (not legal advice)

What this project does and does not do, and why. Licence text quoted from the Quartus Prime Lite 21.1
licence installed with Quartus (`licenses/license.txt`).

- **Only Quartus outputs, from our own designs.** The project compiles its own small designs and
  studies what Quartus produces: RBF bitstreams, plus documented text outputs, namely timing reports
  (`report_timing -show_routing`) and routing back-annotation (`.rcf`). It tests the results on its
  own board. It never decompiles, disassembles or instruments Quartus and never reads its device
  databases (`.ddb` and similar). It doesn't use third-party data derived that way either (see
  `RELATED_WORK.md`).
- **Clause 2.2.7** forbids reverse-engineering the software "except as otherwise permitted by
  applicable law". Nothing here reverse-engineers the software. The bitstream format and the chip's
  configuration are facts about the device.
- **Clause 2.2.8** forbids publishing "the results of any benchmarking or testing of the Licensed
  Software or use such results for Your own software development activities" without Intel's
  permission. That's probably aimed at performance benchmarking, but its wording is broad. In the EU,
  Software Directive 2009/24/EC Art. 5(3) lets a lawful user observe, study and test the functioning
  of a program while running it, to determine the ideas and principles behind it. Art. 8 makes
  contract terms contrary to that null and void. This project relies on that. The licence is governed
  by Delaware law; how that choice of law interacts with EU mandatory rules is not settled here.
- **Database right** (Directive 96/9/EC). The project publishes its own derived model: bit
  positions validated against bitstreams and silicon, in its own format. It doesn't publish dumps of
  Quartus outputs. No RBF/SOF files, timing reports or `.rcf` files are committed; only scripts and
  derived facts are.
- **Out of scope:** bitstream encryption and security features, and other people's product
  bitstreams.
- **Precedent:** Project IceStorm, Project X-Ray and Project Trellis built their databases from
  vendor-tool outputs and documented interfaces, under vendor licences with similar clauses.

## Upstream

- [Issue #3](https://github.com/14sea/Cyclone_CRAM_Mapper/issues/3) (2026-11-22): the cross-die
  results, the header checksum and the 10CL016 LUT model, plus a question about multi-die support
  upstream.
- Follow-ups (2026-11-23): the canon-cell explanation with the 42/42 EP4CE6 result, and the
  intra-LAB routing rule with the blind silicon tests.
- Third comment (2026-11-23): M9K, arithmetic, FF controls, neighbour links, I/O periphery (incl. the
  EP4CE6 periphery CRC note), PLL, clocks, combined demo.
- Fourth comment (2026-11-24): inter-LAB routes written by our tools on silicon, the 8-column LAB-line
  period, the row-dependent drivers, and the `.rcf` oracle method.
- No reply yet. Next ideas, after coordinating with the author: a device-geometry abstraction in
  the repo (`rbfgeom.py`-style), inter-LAB routing (where the author's C4/R4 work could save a lot),
  and C16, the one wire class the repo hasn't covered.
