# Random RAM designs before RAMs of 10 to 36 bits went on by default (2 January 2027, #96)

Branch `research/96-review` at 43d10d4, default settings, `mapping/romval.py` with `RV_RAM=1 RV_GATED=1`. 266 designs: 244 certified, all identical to
Quartus's build of the same placement and routing; 22 refused; none differs; each certified one holds at least one memory block.

| File | Designs | Identical | Refused |
|---|---|---|---|
| `rel_wz`, `rel_wide` (10 to 34 bits, contents 0) | 126 | 118 | 8 |
| `rel_wideunread` (some bits read by nothing) | 40 | 39 | 1 |
| `rel_narrow` (9 bits, random contents) | 60 | 55 | 5 |
| `rel_multi` (2 or 3 memories) | 40 | 32 | 8 |

An earlier run (seeds 971000 on, 21 designs) isn't counted: its wide memories had contents, were built from logic and hold no memory block.
