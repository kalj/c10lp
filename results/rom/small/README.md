# ROMs of 16 to 256 words (#106, Tycho, 31 Dec)

`RV_PARTIAL=1 mapping/romval.py`: the top address pins of the block stay unconnected and read 1. Two designs at each of the 37 usable sites per run.

| run | code | designs | certified | identical to Quartus's build | sites with an identical design |
|---|---|---|---|---|---|
| `romval_small_1.json`, seeds 341000+ | an earlier state of the ROM branch, morning of 31 Dec | 74 | 67 | 67 | 36 |
| `romval_small_2.json`, seeds 371000+ | research/106-small 8dcb593 | 74 | 74 | 74 | 37 |

- No certified design differs from Quartus's build in either run.
- Run 2: in all 74 the source check is a proof, with the ROM contents compared exactly (`flow/srcrom.py`).
- Run 2, control: three contents bits of each of our files changed, one at a time, with the checksums corrected. The comparison reported exactly
  that cell in 222 of 222.
- Run 1, not certified: 6 without a route (router1 still at its old limit), 1 refused by the decoder. Its source check wasn't stored.
- Run 2 used nextpnr without `placer-region.patch` (binary e6480e310879e6a0); see the correction in `../r10/README.md`.
