# checks/m9k106: independent checks for F2, block memory (#106)

Owner: Kepler (independent track; Tycho reviews). Written from the README, `docs/FASM_NAMES.md`, the committed
records (`data/m9k_mode.json`, `out/m9k_*.json`) and Intel's public documentation of the M9K block. Nothing here is
derived from `lib/m9kpatch.py` or `mapping/m9k*.py`: a mistake there should show up as a disagreement here.

A certificate for a design with a block memory claims four things. Each gets its own check.

| | claim | check | where it runs | status |
|---|---|---|---|---|
| C1 | the contents are stored where the table says | `layout_learn.py`: learn the layout from builds, compare with the exported table | where the builds are (benny) | written, 12 controls |
| C2 | the contents written are the source's | `m9k_check.py` rules R1 to R4: the netlist's INIT against the FASM contents | anywhere, on FASM | written, 21 controls for C2 to C4 |
| C3 | the block's mode is what the design needs | `m9k_check.py` rules M1 to M3 | anywhere, on FASM | written (ROM; RAM types are refused until their primitives exist) |
| C4 | every port is driven as the netlist says | `m9k_check.py` rules E10 to E13 | anywhere, on FASM | written |

## C1 `layout_learn.py` (written)

Input: Quartus builds of one memory per (site, layout) with **known random contents**, everything else fixed, and
the set bits inside the block's frames. A cell stores a logical bit when it is set in exactly the builds whose
contents have that bit 1. No model of the layout is assumed, so the result is a second, independent derivation.
48 builds per group make all 9,216 signatures distinct (collision odds about 2^-48 per pair); with fewer the tool says "ambiguous" and never guesses.

Findings: L1 a logical bit with no cell, L2 several cells, L3 a varying cell that is no logical bit, L4 ambiguous,
L5 not exercised, the fixed cells of the group, T1 / T2 / T3 against the table, and P1: two sites whose layouts
are not translations of each other. Exit 1 on L1, L3, T1, T3.

What Tycho provides: an export of the main flow's layout, one line per logical bit
(`{"site", "layout", "addr", "bit", "cell"}`), in the spirit of `checks/own77/export_bits.py`.
What benny provides: the builds file. 48 builds x 6 layouts x the sites chosen (see the criteria: every site for
one layout, two or more sites for the others).

Controls (`test_layout_learn.py`, synthetic scrambled layout): complete learning and agreement; two table entries
swapped (T1 = 2); three missing (T3); a stuck bit (L1); a stray varying cell (L3); a bit stored inverted; six builds
only (ambiguous, no false finding); a translated second site (no P1); a second site with two bits moved (P1).

## C2 `rom_contents.py` (specified)

Needs FASM names for the block, which `docs/FASM_NAMES.md` does not have yet. Proposed, logical and layout-free:

    M9K_X13_Y10.INIT[9215:0] = 9216'h...        logical bit a * width + b, width from the mode feature
    M9K_X13_Y10.PORT_A.WIDTH.X9                 one of X1 X2 X4 X9 X18 X36 (data/m9k_mode.json's width codes)
    M9K_X13_Y10.PORT_A.<pin>.<source wire>      pin = ADDR<k>, DIN<k>, WE, RE, CLK, CLKEN, ...
    M9K_X13_Y10.PORT_A.DOUT<k>.REGISTERED       (and the same for PORT_B)

Inputs: the FASM, and the source's memory contents as the synthesis netlist states them (the `$mem` cell's INIT in
Yosys's JSON, read by this tool itself, or a .mif / .hex). The check:
- R1 every memory of the netlist maps to exactly one block and every used block to one memory;
- R2 for every address and bit, the FASM contents bit equals the source's; addresses beyond the source's depth are 0;
- R3 x-valued init bits in the source: reported with their FASM value (the certificate must say what it assumed);
- R4 the block's width and depth cover the memory's.
Controls: one contents bit flipped; two words swapped; a width one step off (x9 contents read as x18); a memory
with no block; two memories on one block.

## C3 `mode_check.py` (specified)

From the netlist's block primitive parameters to the set of mode features expected, by a table kept in this
directory (`modes.json`: parameter values -> features, written from the docs and `data/m9k_mode.json`):
- M1 a mode feature set that the parameters do not call for, or the reverse;
- M2 a parameter value with no entry in the table: **refused**, not skipped (an unmeasured mode must not pass);
- M3 a `RAW.*` line inside the block's frames (an unexplained bit, as E8 in drc90).
Controls: the RAM bits of `ram_mode_candidates` on a ROM; a registered output without its feature; an unknown
read-during-write value.

## C4 DRC rules for the block (specified; an extension of drc90)

- E10 a block pin the netlist connects has no source in the FASM, or a pin it leaves open has one;
- E11 a block pin fed by two sources; a tap line carrying two drivers (E1 applied to the block's local lines);
- E12 an address pin left open on a used port (the committed silicon note in `data/m9k_mode.json` says an open
  address input reads 1: allowed only where the netlist ties it to 1);
- E13 no clock on a used port, or a clock from a source the certificate does not cover (the local-line clock of
  `out/m9k_fixed.json` until it is validated).
Controls: one seeded fault per rule, plus a clean ROM and a clean RAM.

## What these checks do not cover

The routes' bit codes (the tap and path tables): those are PIPs and belong under the strict table's evidence rules
and the corpus sweep (`checks/own77`). Timing. The behaviour of silicon (power-up output, read-during-write): only
the board tests show that.

## As written (2026-12-29, after the names were settled in docs/FASM_NAMES.md, 6195d92)

C2 to C4 are one tool, `m9k_check.py DESIGN.fasm NETLIST.json`, with the rules of its header: R1 to R4 (contents),
M1 to M3 (mode), E10 to E13 (ports). The sections above were the plan; where they differ, the header is right.
- A memory is a netlist cell whose type is in the tool's `KNOWN` table: today `C10LP_M9K_ROM` only (its port list
  from `yosys/c10lp_m9k_bb.v`). Any other memory cell type or parameter is M2, refused: a new primitive must be
  added here, with controls, before a design using it can pass.
- A cell is matched to its block by `--place CELL=M9K_X_Y`, else by equal contents.
- Assumed and to be confirmed by the first real run: bit `addr * width + bit` of the cell's INIT parameter is the
  logical bit of the same index in the FASM's INIT.
- C1 reads the export of `mapping/m9klayout_export.py` (`results/m9k106/layout_export.jsonl.gz`). `--table-only`
  lists, per layout, the sites whose table layout is not a translation of the commonest one (S1).

## C5: block-route codes (`route_codes.py`, F2 step 1)

Checks the measured codes of the block's routing hops (out of `M4K_BUFFER`, into `M4K_*` inputs) before any enters
the table. Inputs: the codes file of `mapping/m9kcodes.py` (hop, uses, cells) and the routing table exported by
`checks/own77/export_bits.py`. Findings C1 to C6 and the position-class summary are in the script's docstring.

- **Kind** of a hop: source kind and index, destination kind and index, and the other end's offset from the site.
  The same kind at another site is the same switch of the block's pattern; C1 compares their codes relative to an
  anchor (the lowest cell of the table's PIPs into that destination; for the block's own inputs, which the table
  lacks, only the code's shape).
- **Assumption R1:** the cell triples of the codes file use the table export's convention (frame, byte, plane).
  If not, C2 finds nothing and C6 fires everywhere; both are visible.
- **Block hops** also include hops into or out of `LOCAL_INTERCONNECT` nodes of the block columns (X13, X25),
  the block's own local lines; these destinations are in the routing table, so they get a table anchor.
- **Assumption R3 (row space):** positions along a column are `byte + PLANE_START[plane]`, the table copied
  from `lib/lutpos.py` as data; shapes and distances are taken in (frame, row).
- **Assumption R2:** node names follow `KIND_X_Y_N_I`; other names are reported ("not a block hop"), not judged.
- **Limits:** the measurement removes cells seen with the destination undriven, so a code bit that is also set by
  something common is lost upstream and shows only as C3 (size) or C5 (same code). A code wrong in the same way at
  every site passes C1. C1 by shape does not see a code that sits in the wrong place with the right shape.
- I read `mapping/m9kcodes.py`'s docstring and output statement for the file format; the checker shares no code
  or table access with it.
