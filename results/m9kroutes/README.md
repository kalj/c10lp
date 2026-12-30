# M9K route corpus with random pins (#106 F2 step 1; benny, 2026-12-30)

`mapping/m9kroutes2.py` (research/106 f277a04, merged into master): rom2 builds at all 56 M9K sites × 7 layouts ×
18 pin draws (seeds 7000–7017) = **7,056 builds, all ok**. Each build moves the five pins (A, B, C, D, Q) to package
pins drawn from its seed (the 65 pins mapping/iomux.py found honoured, minus the Vidor's own). route.json and .rbf stay
on benny (c10lp-m9k/out/m9kroutes2, out/tmp/rcf_m9k2).

`m9kroutes2_counts.json`: per site, `builds` and `hops` = block hop → number of builds routing it. A block hop is one out
of the M9K's output buffer (`M4K_BUFFER → R4 / C4 / LOCAL_INTERCONNECT`) or into the block (`→ M4K_*`). Hop names
only, no bits.

**Spread** (126 builds per site)

| | Hops | ≥ 10 uses | ≥ 5 uses | < 5 uses |
|---|---|---|---|---|
| All 56 sites | 8,564 | 2,861 (33.4%) | 5,461 | 3,103 |
| Output hops (M4K_BUFFER →) | 7,250 | 2,721 | | |
| Into the block (→ M4K_*) | 1,314 | 140 | | |

- Per site: 136–168 hops, 22–45% of them with ≥ 10 uses (median 34%).
- Pilot, same 2 sites × 28 builds: random pins 113 / 119 hops vs fixed pins 64 / 45 (zen's m9kroutes.py design).
- Discovery: new hops first seen per draw were 3,425, 1,385, 902, … down to ~80 per draw at draw 18. The set is close
  to saturated, but has a long tail (1,167 hops seen in exactly 1 build).
- Projection if the use rate stays the same: 2× builds → ~64% of hops with ≥ 10 uses; 3× → ~70%; 4× → ~77%.
