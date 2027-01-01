# ram-const: how Quartus builds a RAM whose data input has a constant bit (#106)

Worker, 1 Jan 2027, 09:55-10:35. Fresh worktree c10lp-rk106 at research/106-ram 81493d5. 312 Quartus builds (`ramc.py`, 177 s in all
at 16 parallel; about 6-9 s each), through xdev.build_one with one design added in the script (lib/xdev.py unchanged):
`ramp:cst{W}x{D}_{pins}_{contents}` = xdev's `ramp:sdpn9x512` / `ramp:sdpn9x32` (dual old, every input from one of the 28 placed
registers, placement from the seed) with data pin Dk tied to 1'b0 or 1'b1.

- Sizes 512 x 9 and 32 x 9; positions X13_Y9 and X25_Y10; seeds 9100-9102.
- Per (size, position, seed): the partner (`sdpn`, Dk from its register); Dk tied to 0 and to 1 for k = 0, 2, 3, 8 with xdev's random
  contents (r7); D0 = 0 and D8 = 1 together; and Dk tied to 0 / 1 with column k of the contents equal to the constant (`_f`), each with
  its own partner (Dk from its register, the same forced contents). 26 builds per group, 12 groups.
- Read three ways (`anal.py`): the fitter report (RAM summary row, M9Ks, memory bits, logic elements), the RCF (what drives each data
  input atom's PORTADATAIN, from where), and lib/m9kblock.read(ram=True) plus the set cells of the block's band outside the contents
  array. Counts in `summary.json`; cells stay on benny.

**Control:** in all 12 partners and all 96 forced-contents partners every data pin Dk is routed from its register d[k]. (No
"CONTROL FAILED" count.)

## Answer

| data pin | what Quartus does | fitter | RCF | block configuration |
|---|---|---|---|---|
| tied to 1 | **(a) leaves the pin unconnected**, no configuration cell | unchanged: 1 M9K, Simple Dual Port, 9 x D on both ports; +0 logic elements | no route to that pin (96 of 96) | no cell differs from the partner in all 6 builds of any (size, position, pin) (0 of 16) |
| tied to 0 | **(b) routes a constant from a logic element** | unchanged block; **+1 combinational logic element** (96 of 96) | net `~GND` from an LE_BUFFER in the block's row, 2 hops (56) or 3 hops (40) | only the route's own cells (below) |
| D0 = 0 and D8 = 1 | both of the above | +1 logic element (12 of 12) | D0 from `~GND`, D8 not routed (12 of 12) | as above |

- **(c) no column is removed:** in all 204 tied builds the fitter shows 1 M9K at full width (9 x 512 or 9 x 32 on both ports), also
  when column k of the contents equals the constant (48 + 48 builds). The contents read back equal to the partner's in 192 of 192
  single-pin builds (m9kblock words, all columns); at 512 x 9 with column k forced, column k reads as the constant in 48 of 48.
- Layout and mode (m9kblock.read) are the partner's in 204 of 204 (512 x 9: x18/dual old; 32 x 9: 36x256/dual old); 0 config-bit
  problems.
- The other 8 data pins keep the partner's route in 184 of 192 single-pin builds (8 with some other data pin rerouted).

## Cells that depend on the constant: none

- Tied to 1 against its partner: 0 cells outside the contents array differ in all six builds of a (size, position, pin); the cells
  that do differ follow the seed's route.
- Tied to 0: 8 cells in 6 of 16 (size, position, pin) groups differ in all six builds. All 8 are cells of the `~GND` route into the
  pin, not of the constant:
  - 5 are each exactly one hop "local interconnect line -> PORTADATAIN bit k" (`anal4.py`: set in every one of the 156 builds at that
    position that use the hop and in no other; Jaccard 1.0).
  - 2 are line-select cells of the pin shared by several lines (`anal4.py`, last step): set exactly when the pin is fed from
    I26 / I31 / I74 (D0 at X25_Y10) or I18 / I54 (D8 at X13_Y9), whatever drives the line (register or ~GND), and clear whenever the
    pin is fed from another line or not routed (156 of 156 each).
  - The `~GND` route is the same in all six builds of a group (its source is a fixed logic element next to the block), so its cells
    show as seed-independent.
- Tied 0 against tied 1 of the same pin and contents: the routes always differ (one routed, one not), so this pair can't separate a
  constant cell from route cells; the partner comparison above does.

## What this means for the flow

- Tied to 1: leave the pin without a route; the block takes 1 from an unconnected data input (as for unused address pins A1-A8).
- Tied to 0: drive the pin from a constant-0 logic element like any other net (one LUT, routed); no block cell changes.
- No column or block change in either case, whatever the contents.
