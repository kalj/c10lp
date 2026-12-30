# m9k-read (#106 criterion 3): lib/m9kblock.read() on the measurement builds (benny, 30 Dec 23:15–23:50)

Reader at research/106-read c489161, after the clock fix; the first run was at 4e300ff. Input: the 17,248 M9K measurement
builds (c10lp-m9k rom2 + c10lp-m9kp rom2p, as `../input_diag/`). The m9k-holdout builds are not used. Scripts: `read1.py`
(per build), `left2.py` (unnamed bits), `step34.py` (other blocks, controls). Per-build bit lists stay local.

**1. Contents, layout, configuration**
- 17,248 of 17,248: words equal xdev.rom_words(seed, w, d) (9x512 as 18x512 with bits 9..17 clear), layout correct,
  **0 config problems**.
- At 4e300ff, 15,522 had a config problem. Three USED bits are not layout configuration (`cfgbits*.py`):
  - (-10,-32) and (-11,-32) select the clock source.
  - (-5,-17) is a cell of the hop into control input I1, set for 9 of its 26 source lines (I15, 19, 23, 27, 36, 50, 63,
    72, 82) and clear for 17. This holds at all 56 sites without exception.
- **The read clock against the clock in .route.json**:

| read \ route | control input I0 | control input I1 | block clock buffer |
|---|---|---|---|
| I0 | **8,530** | 0 | 0 |
| I1 | 0 | **6,921** | 0 |
| BUF | 0 | 0 | **1,797** |

- **(-5,-17)** is now owned by the I1 route. In 1,661 of the 1,726 builds where it is set, the input code of the I1 hop
  holds it. In the other 65 it is left as unnamed: that line's control-input code (m9k-contrast step 1) lacks the cell.

**2. Unnamed bits.** 64.6 set unnamed bits per block before subtracting routes. 42.0 remain (median 38) after
subtracting the cells of every routed hop with a code: the table export at 20dfaa0 (every PIP with bits), the M9K output
codes, and the input codes after m9k-contrast step 1 with rule 2. Grouped by offset (frame - F[X], unrolled - ROW[Y]'s),
`left2.json.gz`:

| Region | Decided by | Offsets | Bit-instances |
|---|---|---|---|
| block routing frames (offset 256–285) | one routed hop (Jaccard ≥ 0.99) | 8 | 6,152 |
| | mostly one hop (0.9–0.99) | 14 | 8,169 |
| | neither | 961 | 660,691 |
| | rare (≤ 1% of every layout) | 604 | 13,278 |
| frames shared with LAB X-1 (offset -11..-1) | neither | 20 | 36,469 |
| | rare | 16 | 418 |
| | **layout alone** | **0** | |

- **No unnamed bit is decided by the layout alone.** Tycho's 8 layout-only offsets (from builds at 4 sites) appear here
  in only 12–42% of 18x512 / 36x256 builds and ~0 elsewhere. Their best single-hop predictors are M9K output hops
  (M4K_BUFFER → R4 / local line X-1; Jaccard 0.31–0.98, (264,3) at 0.975). So they are routing, as guessed, not layout
  config.
- **The bulk is in the block column's routing frames and follows routing.** Weighted by bit-instances, the best-matching
  hops are M4K_BUFFER → LOCAL_INTERCONNECT X-1 (272k), R4 → LOCAL_INTERCONNECT (183k + 44k + 19k), M4K_BUFFER → R4 (58k),
  LE_BUFFER → R4 / LI (~78k). Most of these hops are "not in the table" or "not priced", so no code subtracts them. No
  single hop decides most offsets: they are mux cells shared between several hops (two-hot codes) or hops without codes.
- So what criterion 3 still needs is **codes for the block column's routing**, chiefly the M9K output drivers into local
  lines X-1 and R4 → local line at the block column. It does not need more block configuration.

**3. The other 55 blocks** of 200 random builds: 11,000 of 11,000 read as unused with no config problem. 542 have unnamed
set bits: routes through those blocks' frames.

**4. Controls**
- 20 builds with one bit flipped in the used block (10 named config bits, 10 contents bits): 20 of 20 reported. Each
  contents flip changes exactly that word.
- 20 builds with one clock select cell flipped: 20 of 20 read as another source (I0 ↔ I1 11, I0 → BUF 2, BUF → I0 1) or
  as a problem (both cells set, 6).
