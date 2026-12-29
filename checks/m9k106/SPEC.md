# checks/m9k106: independent checks for F2, block memory (#106)

Owner: Kepler (independent track; Tycho reviews). Written from the README, `docs/FASM_NAMES.md`, the committed
records (`data/m9k_mode.json`, `out/m9k_*.json`) and Intel's public documentation of the M9K block. Nothing here is
derived from `lib/m9kpatch.py` or `mapping/m9k*.py`: a mistake there should show up as a disagreement here.

A certificate for a design with a block memory claims four things. Each gets its own check.

| | claim | check | where it runs | status |
|---|---|---|---|---|
| C1 | the contents are stored where the table says | `layout_learn.py`: learn the layout from builds, compare with the exported table | where the builds are (benny) | written, 10 controls |
| C2 | the contents written are the source's | `rom_contents.py`: source init values against the FASM contents features | anywhere, on FASM | specified below |
| C3 | the block's mode is what the design needs | `mode_check.py`: the mode features against the netlist's primitive parameters | anywhere, on FASM | specified below |
| C4 | every port is driven as the netlist says | an extension of `checks/drc90/drc.py` (new rules E10 to E13) | anywhere, on FASM | specified below |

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
