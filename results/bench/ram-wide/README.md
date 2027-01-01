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
| logical data bit k -> input pin | Dk. Checked by the known (pin, line) codes of m9kram_ports.json for k = 0-8: 372 of 372 uses read the code of Dk set, 0 clear, 0 another pin's. D9-D35 have no codes yet (part 2) |
| logical address bit k -> pin | A(k+1) for write, B(k+1) for read. 376 of 376 (A) and 401 of 401 (B) uses with a known code read it set, 0 clear, 0 another pin's. Not connected: A0 and B0, and the pins above the depth (32 words: A6-A8 / B6-B8; 16 words: A5-A8 / B5-B8). No route goes to them |
| what unconnected address pins read | 1. Contents of a 32-word memory sit at layout addresses 224+w, of a 16-word one at 240+w, in all 24 of 24 builds. For depth 256, word w is at address w |
| contents, word w bit b | the 36x256 layout's cell (address w OR (256-D), column b). Cells outside W x D are 0, in 66 of 66 builds |
| read data bit k -> buffer | M4K_BUFFER I(18+k) for k = 0-17, I(k-18) for k = 18-35, in 66 of 66 (as FIRST_BUFFER["ram"] = 18 for 9 bits) |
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
