# ram-narrow: unused M9K pins in narrow simple-dual-port RAMs (#106)

Worker, 1 Jan 2027. Builds in worktree c10lp-rn106 (research/106-ram 4f0299e7), Quartus, `ramp:sdpnWxD:SITE:SEED` (xdev: W bits
x D words, unused pins not connected, contents `rom_words("r7", W, D)`). Reference corpus: the 1,800 `ramp:sdpold` builds
(9x512, seeds 200-499, 300 per site) in c10lp-ram106. Pins and lines are taken from the route files only (`rcfroutes.json`,
the last wire of each route into PORTAADDR / PORTBADDR / PORTADATAIN / PORTAWE). Findings and counts only; cell lists stay on benny.

## Builds (1)

13 sizes x 6 sites (X13/X25, Y9-Y11) x seeds 200-205 = 468 jobs, 466 built + 2 cached, 0 failed (`rn1.sh`, `ramn.py`):
1x512, 2x512, 4x512, 8x512, 9x512, 9x256, 9x128, 9x64, 9x32, 8x256, 8x128, 8x64, 8x32. 36 builds a size.

## Port codes used for the test

Per (site, pin, line) from the sdpold corpus, lines with >= 5 uses: the cells set in every use, less the line's tap (set in every use
of that line whichever pin it feeds), less cells set in every / over 80% of sdpold builds, and **only cells that are a function of
that pin's line** (for every line of the pin with >= 5 uses: set in all or in none of its uses). One-cell codes stay.
3,980 codes (1,125 of them one-cell); every unused pin had 11-12 known cells (mean 11.99) at its site.

Earlier definitions failed their controls and are not used (scripts kept locally as narrow_v1..v6):
- No line-function filter: a connected pin with its own code and all other connected codes explained still showed some other
  known cell of that pin in 44% of cases (4,602 / 10,374), the same rate at which unused pins "failed" (1,034 / 2,340). Those
  cells were set in the same-site/seed sdpold build too in 97% of cases: routing nearby, not the pin.
- Only cells set in <= 2% of non-using builds: 82 codes left; connected pins passed as unused 4,100 times. No use.

## Unused pins (2) and controls (5)

| | count | result |
|---|---|---|
| unused pins (by physical pin, see 3), all known cells of the pin clear | 2,340 | **2,340 pass, 0 fail** (even seeds 1,170 / 1,170, odd 1,170 / 1,170) |
| 9x512: unused pins | 36 builds | **0** (all 28 pins connected) |
| connected pin that would pass as unused (other connected codes explained) | 10,296 | **0** |
| connected pin: own (pin, line) code all set | 10,047 | 10,047 set, 0 not; the other 249 connected pins are on lines with < 5 uses (no own code) |
| baseline (connected pin, all connected codes explained, any other known cell of the pin set) | 10,296 | 249 set (not checked one by one against the 249 with no own code) |

Unused pins per size: 1x512 288, 2x512 252, 4x512 180, 8x512 36, 9x512 0, 9x256 72, 9x128 144, 9x64 216, 9x32 288, 8x256 108,
8x128 180, 8x64 252, 8x32 324.

## Address bits -> pins (3)

The route's port names are the atom's (logical). The physical pin of a route is the pin whose (pin, line) code is set for the
route's line; per size and logical pin the majority over its 36 builds. Votes: 9,280 for the chosen pin, 0 for another pin,
767 ambiguous (two pins' codes set), 249 no code (see above).

| D | write address w[k] | read address a[k] | data d[k] | WE |
|---|---|---|---|---|
| 512 | A k (k = 0..8) | B k | D k | WE |
| 256, 128, 64, 32 | **A k+1** (A0 unused, then from A1 up; the top pins unused for D < 256) | **B k+1** | D k | WE |

All 286 (size, logical pin) entries follow this, 0 exceptions. So "bit 0's pin first, then from the top" is **not** what we see:
for D < 512 bit 0 goes to pin 1, bit k to pin k+1, and pin 0 and the pins above log2(D) are left unconnected.

## Contents (4, 5)

Read in the 9x512 layout (m9kpatch.cell) and compared with `rom_words("r7", W, D)` through the mapping above, the unused address
pins taken as **A0 = 0, A1-A8 = 1**: logical word i is at physical word 512 - 2D + 2i (D = 256: 2i; D = 32: 448 + 2i).

| size | contents bits as expected | other positions set |
|---|---|---|
| all 13 sizes, 468 builds | 100% (e.g. 9x512 165,888 / 165,888; 8x32 9,216 / 9,216) | **0** (unused columns and unused words all clear) |

## Against sdpold at the same site and seed (4)

36 pairs a size. "Consistent" = differs in >= 90% of the pairs.

| sizes | consistent differing block cells | of them set in narrow | other differing cells (routing), summed over the 36 pairs |
|---|---|---|---|
| 1x512, 2x512, 4x512, 8x512 | 0 | 0 | 524, 464, 341, 72 |
| 9x256 ... 9x32, 8x256 ... 8x32 (all D < 512) | 5, the same 5 for all eight sizes | 2 | 152-222 |

Of the 5 (D < 512): one is m9kblock.WIDTH[(18, 512)] (clear in narrow), one is a MODES["dual old"] set-cell (clear in narrow),
and three are not named in m9kblock (two set, one clear in narrow). Width below 9 at D = 512 changes no configuration cell.

## Verdicts

1. Unused pins: every known code cell of an unused pin is clear (2,340 / 2,340), under a code definition that never lets a
   connected pin pass as unused (0 / 10,296).
2. Address mapping for D < 512: bit k -> pin k+1 on both ports; pin 0 and pins above log2(D) unconnected. Data pins unchanged.
3. Contents follow the mapping with unconnected address pins read as A0 = 0, A1-A8 = 1; nothing else is written.
4. D < 512 sets a different block mode than 9x512 (5 cells, the same for every D < 512); W < 9 at D = 512 changes nothing.

No table edits. Scripts: `narrow.py` (the analysis; output json stays local because it holds cell lists), `ramn.py` + `rn1.sh` (builds).
