# ram-wide, part 1: how Quartus builds RAMs wider than 9 bits (#96, #106; 1 Jan 2027)

For PicoRV32's register file (32 words x 32 bits, two read ports). Worktree c10lp-rw106 at 81493d5 (research/106-ram), Quartus builds through
xdev.build_one with a design added by `ramw.py` (lib/xdev.py unchanged):

- `ramw:{W}x{D}_p:SITE:SEED`: altsyncram DUAL_PORT, mixed-port read-during-write OLD_DATA, one clock (B), port A writes (address w, data d,
  write enable we), port B reads (address a, registered), output unregistered and XOR-ed into Q. The registers a, w, d[0..8] and we are placed
  from SEED exactly as `ramp:sdpn9x256` (the other d bits are free). Contents `xdev.rom_words("r7", W, D)` (random), in rom.mif.
- Sizes 256x10, 256x16, 256x18, 32x18, 256x20, 256x32, 256x36, 32x32, 32x36, 16x32, each with the partner 256x9: the same design, seed and
  placement. Positions X13_Y9 and X25_Y10, seeds 9200-9202: 66 builds.
- `ramw:32x32_2r`: the same 32x32 memory in plain Verilog, read at two registered addresses, in 6 builds. xdev's qsf turns RAM inference off
  (AUTO_RAM_RECOGNITION OFF), and the first 6 builds came out as 1,144 registers with no M9K. Those builds are kept aside locally; the 6 used
  here have the setting ON for this design only.
- Contents control `ramw:{W}x{D}_f{w}.{b}`: the same build (X13_Y9, seed 9200) with logical word w, bit b flipped. 20 distinct random
  (w, b) per size (fixed seed per size), 200 builds.

In all, 272 builds ran in 178 s, all OK. The analysis scripts are `wa.py` (fitter report, RCF, m9kblock.read), `wb.py` (contents, line ends),
`wc.py` (which physical pin, from the line codes), `wd.py` (config cells vs the partner) and `we.py` (contents control).

## Findings

| | 256x10 .. 256x36, 32x18, 32x32, 32x36, 16x32 (all 10 sizes, 6 builds each) |
|---|---|
| blocks | 1 M9K each. Fitter RAM Summary: Simple Dual Port, implementation = the logical size, mixed-port RDW "Old data" |
| layout / mode (m9kblock.read, ram=True) | 36x256, "dual old", clock BUF, 0 config-bit problems, in 66 of 66 |
| config cells vs the 256x9 partner | none differs in all 6 builds of any size (named or unnamed). What differs in single builds are routes: cells of line codes of pins with no codes yet (D9-D35) and lines without a learned code |
| logical data bit k -> input pin | Dk. Checked by the known (pin, line) codes of m9kram_ports.json for k = 0-8: 372 of 372 uses read the code of Dk set, 0 clear, 0 another pin's. Part 1's designs read every bit; when a read bit is unread, Quartus packs the data pins (see part 2) |
| logical address bit k -> pin | A(k+1) for write, B(k+1) for read. 376 of 376 (A) and 401 of 401 (B) uses with a known code read it set, 0 clear, 0 another pin's. Not connected: A0 and B0, and the pins above the depth (32 words: A6-A8 / B6-B8; 16 words: A5-A8 / B5-B8). No route goes to them |
| what unconnected address pins read | 1. Contents of a 32-word memory sit at layout addresses 224+w, of a 16-word one at 240+w, in all 24 of 24 builds. For depth 256, word w is at address w |
| contents, word w bit b | the 36x256 layout's cell (address w OR (256-D), column b). Cells outside W x D are 0, in 66 of 66 builds |
| read data bit k -> buffer | M4K_BUFFER I(18+k) for k = 0-17, I(k-18) for k = 18-35, in 66 of 66 (as FIRST_BUFFER["ram"] = 18 for 9 bits); with unread bits, k is the packed index (part 2) |
| write enable | from the line through M4K_LEFT_CONTROL_INPUT I11 in 56 of 66 builds; I9 in 10, all X25_Y10 seed 9202 (10 of its 11 sizes) |

**Contents control: 200 of 200 flips change exactly the predicted cell and nothing else outside the frames' CRC bytes.** That is 20 per size;
72 of the flips are on bits 9-35. (`we.py`; `wd.py`'s first pass compared whole bitstreams, CRC bytes included, so it saw 8-26 bits per flip,
with the predicted one among them every time.)

### Names (RCF and fitter report)

| size | fitter RAM name | RCF block atoms = read-data nodes |
|---|---|---|
| 256x9 | `altsyncram:u\|altsyncram_q5d1:auto_generated\|ALTSYNCRAM` | `altsyncram:u\|altsyncram_q5d1:auto_generated\|q_b[k]` |
| 256x10 | `..._a8d1:...` | `..._a8d1:auto_generated\|q_b[k]` |
| 256x16 | `..._m8d1:...` | `q_b[k]` |
| 256x18 and 256x36 | `..._q8d1:...` (the same name for both) | `q_b[k]` |
| 32x18 and 32x36 | `..._45d1:...` (the same name for both) | `q_b[k]` |
| 256x20 | `..._c8d1:...` | `q_b[k]` |
| 256x32 | `..._i8d1:...` | `q_b[k]` |
| 32x32 | `..._s4d1:...` | `q_b[k]` |
| 16x32 | `..._u4d1:...` | `q_b[k]` |

Each data bit is an atom of its own: `q_b[k]` with port PORTADATAIN[0]. The read data leaves through the same name (the net `...|q_b[k]`). The
address ports are PORTAADDR[i] and PORTBADDR[i], and the write enable is PORTAWE. So the RCF has W atoms per block, all at the one position.

### The same 32x32 memory read at two addresses (inferred, 6 builds)

- **Two blocks**: 2 M9Ks, 2,048 memory bits. Quartus names them `altsyncram:mem_rtl_0|altsyncram_jki1:auto_generated` and `...mem_rtl_1|...`,
  with atoms and read-data nodes `...|ram_block1a{k}`, k = 0-31.
- Each block has its own full write port (5 + 32 + 1 routed inputs) and one read port. The write data is duplicated: both blocks hold the
  whole memory (at 224+w, in 12 of 12 blocks).
- Both blocks are 36x256 "dual old", with the same buffer rule as above.
- They are not placed: the qsf's block location names the instance `u`, which the inferred design doesn't have. Quartus put both in the
  column of the seed's site, 1-5 rows apart (X13_Y8/Y10, X13_Y3/Y8, X13_Y12/Y13, X25_Y4/Y6, X25_Y5/Y8, X25_Y14/Y18), never at the site.

So PicoRV32's register file is 2 blocks at 36x256 with bits 0-31, one per read port, both written together.

# ram-wide, part 2: the routes of data pins D9-D35 and read buffers I0-I17, I27-I35 (#96, #106; 1 Jan 2027)

Same worktree (c10lp-rw106, 81493d5). Design `ramp:sdpw36:SITE:SEED` (scripts2/rampw.py): a simple dual port 36x256 "dual old" RAM.
- Its registers a[7:0], w[7:0], d[35:0] and we are in one shift register, each in a real LAB slot drawn from SEED (±6 columns / ±8 rows).
- Each read bit has a register s[k] of its own, placed as xdev's sdpoldq.
- In a fifth of the builds, 12 read bits are left unread (no s[k]).
- Contents r<SEED>.

Builds, all OK:
- rampw: seeds 10000-10399 at the six ready positions (X13/X25, Y9-Y11), 2,400 builds. The first 100 passed the pwcheck.py gate.
- rampw3, the output top-up: seeds 20000-20099, fully read, at Y1-Y8 and Y12 in both columns, 1,800 builds. See "Outputs" for why.
  Its yield check: 20/20 builds route all 36 read pins at the asked position.

Even seeds measure, odd seeds are held out (routes wA/wB, wC/wD).

## Findings

**Unread read bits are packed.** When a read bit is read by nothing, Quartus leaves its column out of the block and packs the rest down.
- In the 480 builds with 12 bits unread, only 24 data pins are routed.
- Logical bit k goes in on physical pin D(k − unread bits below k), and comes out at M4K_BUFFER I(18 + k' mod 36), k' the packed index.
  This holds in 11,688 of 11,688 read uses there and 68,868 of 68,868 in fully read builds (outpins_packed.txt). The logical index fails 10,767 times.
- For the inputs: with the 512x9 codes, 665 of the 675 uses that looked wrong fit the packed pin exactly; the other 10 have no known code set.
- The RCF keeps the logical name q_b[k].
- Tycho confirmed this on research/106-multi, where it also hits 9-bit RAMs (a 512x9 design with 4 unread bits was certified and proven but
  differed from Quartus's build in 2,204 bits); the flow now packs the netlist the same way.
- Tycho also found that a write-data register which only feeds an unread bit is deleted by Quartus, for instance a counter's top bits. The
  flow now removes it too (opt_clean after the packing).

**Names follow the logical width.** All 2,400 rampw builds are altsyncram_q8d1: the 1,920 read as 36 bits and the 480 packed to 24.

## Input pin codes (m9kram_ports_w36.json, portsw4.py; pushed 692df134)

m9kramports' rule on the physical pin names:
- Held out: D9-D35 17,725 right, 0 wrong, 0 double; D0-D8 6,850 right, 0 wrong; A1-A8 7,817 and B1-B8 7,831 right; WE 765 right.
- Another line's code fails in every use.
- Against m9kram_ports.json: 172 of 173 D codes and 160/160 A and B codes are the same. D0 line 81 has one extra cell in the 36x256 builds,
  so its old code is kept.

## Entry candidates (the ram-in form)

**Inputs** (x13_entry_candidates_w6.json.gz, x25_entry_candidates_w6b.json.gz; scripts2/chain.sh, x25.sh): the c5 pipeline with wA/wB added.

| | LI in | control input in | control: "in" in the pushed file |
|---|---|---|---|
| X13 (c5's route set) | 893 (c5: 538) | 80 (65) | 603 of 603 in, same code (incontrol_x13.txt) |
| X25 (the X25 file's own route set, stepc3) | 1,026 (404) | 79 (55) | 457 of 459 in, same code (incontrol_x25.txt) |

- The two X25 hops not in are C4 I10 → LI I13 at rows 9 and 10. They are now "codes differ between the sites of the class": the new
  builds grow the class to 20 rows, and its row-0 member's code is frames 1449/1451, not 1449/1450. This is a stricter outcome, not a
  contradiction.
- A first X25 run on c5's X13 route set gave 13 of the file's "in" as thin (too few X25 builds there); it was replaced by this one.
- The X13 run took 4 minutes against c5's 2.5 hours. The n-1 rule's "always set" list of a class is the AND over its uses, and with the
  varied 36x256 builds it holds 2 cells instead of about 2,000. The rule is unchanged.

**Outputs** (x13_out_candidates_w36b.json.gz, x25_out_candidates_w36b.json.gz; scripts2/o36_run.sh, o36b_run.sh):
- ramout_codes kept only M4K_BUFFER I18-I26 (9 bits), so ramout_codes_w36.py takes I0-I35.
- The class key is the ROM's, with y mod 4, unchanged. With rampw's Y9-Y11 alone, every new pin's class had 1 site: 0 of 608 new-pin
  hops were in. Hence the top-up rows.
- With them, every read pin has outputs in: X13 1,213 in (I0-I17 and I27-I35: 11-30 each), X25 1,212 (14-26 each).
- Control (outcontrol.txt): all 207 X13 and 196 X25 outputs that are in in the pushed files are still in, with the same code.

## Ready lines (ready_w36.txt)

m9kramentry in a scratch copy with m9kram_ports_w36.json, the input candidates above and the o36 output files.
- D9-D35: 15-18 lines per pin at each of the six positions, except D24 and D35 with 4.
- A1-A8 and B1-B8: 20. D0-D8: 16-18. WE: 15-16.
- Every position reports "missing: pins". That comes from MS.match, written for 9 data pins; it is not looked into here.

# ram-wide, part 3: X13 output top-up for X13_Y9 bit 17, X13_Y10 bit 14, X13_Y11 bit 13 (#106; Tycho 1 Jan ~13:30)

Goal: at least one output "in" for the three data bits that stopped the X13 positions' widths (bit k leaves at M4K_BUFFER I(18+k mod 36)).
Result: all three have outputs in: X13_Y9 bit 17: 3, X13_Y10 bit 14: 1, X13_Y11 bit 13: 2. So X13_Y9 and X13_Y10 have an output for every
bit 0-35, and X13_Y11 for every bit but 34 (not a goal). X13 outputs in: 1,213 (o36b) -> 1,664 (o36f); no bit lost any; controls: all
"back" (438 pooled classes), codes control A/B PASS.

Method: the part 2 chain (ramout_codes_w36 -> m9kown -> ramout_check -> ramoutentry -> rampool_out, X13 only) with more 36x256 rampw builds
(c10lp-rw106, 81493d5), in new route folders so part 2's o36b stays as pushed:

| step | builds | sites (X13) | seeds | routes | chain | bits 17 / 14 / 13 in |
|---|---|---|---|---|---|---|
| part 2 (o36b) | 4,200 | Y1-Y12 | 10000-10399, 20000-20099 | wA-wD | o36b | 0 / 0 / 0 |
| rampw4 | 500 | Y1, Y2, Y5, Y6, Y7 | 20100-20199 | wE / wF | o36c | 0 / 1 / 2 |
| rampw5 + rampw6 | 600 | Y13, Y17 | 20200-20499 | wG / wH | o36e | 0 (1 thin) / 1 / 2 |
| rampw7 | 600 | Y9, Y13, Y17 | 20500-20699 | wG / wH | o36f | 3 / 1 / 2 |

Why bits 14 and 13 were out (x13_out_missing_why_o36b.txt): an output class (the ROM's key, y mod 4 per column) has at most 3 sites in Y1-Y12,
and the pool needs 3 sites with a tested code (>= 10 measurement uses). The routes of those bits were used 5-9 times at a third row
(bit 14: Y2, Y6; bit 13: Y7); 100 more builds per row gave them the uses.
Why bit 17 needed more rows: of its four routes two were held by untested claims; C4_X12_Y5_N0_I18 goes 4 rows down, so at Y1 it would need
C4 row -3 (off the chip) and its class can have at most 2 sites in Y1-Y12; C4_X12_Y10_N0_I6 was used only 4 times in 50 measurement builds at
Y5. Y13 and Y17 (y mod 4 = 1, in the data so far only from 9-bit ROM builds, which never use I35) gave both classes third and fourth sites;
rampw7 then gave Y9 the held-out uses (C4_X12_Y5_N0_I18 was thin: 7 of 10). In o36f also R4_X9_Y9_N0_I24 is in (its claim was tested).

Files: x13_out_candidates_w36f.json.gz (the ram-out form, replaces x13_out_candidates_w36b.json.gz for X13), x13_out_per_bit.txt ("in"
per bit and step), x13_out_missing_why_o36b.txt (the o36b analysis: each zero bit's routes and the rows their classes lack), scripts3/
(rampw4-7.py = rampw3.py with SITES/SEEDS/route folders changed; the w36f chain copies = the pushed w36b ones with the route folders
wE-wH added and paths -> o36f; the drivers). x25_lines.txt: the X25 lines no wide data pin has in m9kram_ports_w36.json (see below).

## X25: lines no wide data pin can use (x25_lines.txt)

24 lines at X25_Y9 and X25_Y11 (39, 41, 42, 44, 46, 48, 49, 51, 53, 55, 56, 57, 59, 60, 61, 64, 67, 68, 69, 71, 73, 75, 77, 78), the same
+ 65 at X25_Y10, have entry switches "in" but no pin in m9kram_ports_w36.json. Not a chip limit: in the 4,200 part 2 builds about 2,500
paths end on each of them (65,160 in all), carrying data bits (every d0-d35 34-39 % of the time) and the addresses. Not too few samples:
portsw4's local learning has codes for 16-18 pins on each of them, but every one is 1 cell beyond the cells set in > 80 % of builds, so
the "whole code" rule (2 cells beyond those) leaves them out (held out D9-D35: 10,011 uses with a 1-cell code). A retry that subtracts
only the cells set in every build (as for WE) is not usable (1,714 doubles, 54 wrong, 150 control passes for D9-D35). A per-pin rule
would be needed.
