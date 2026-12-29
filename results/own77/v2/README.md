# own_design.py v2 (checks/77 49767ab) on 500 corpus builds, table at master 1ca2d34 (benny, 2026-12-29)

Findings only: counts, PIP names, bit positions, per-build totals. No set-bit lists of builds (Karl, 2026-12-29).

| Run | Table | Builds | Time | Peak RSS |
|---|---|---|---|---|
| `findings_v2_raw500` | export at 1ca2d34 (1,151,246 PIPs) | 500, unfiltered set bits (all beyond lo_quartus_0000, CRC bytes skipped) | 31 s | 1.09 GB |
| `findings_v2_filt500` | same | the same 500, routing zone minus LUT cells, `"filtered": true` (D1 skipped) | 13 s | 0.79 GB |
| `findings_v2_seeded500` | same, one code bit dropped from 3 PIPs (`seeded302.json`) | unfiltered | 30 s | 1.09 GB |

The 500 builds: 400 chosen to cover worklist claimants (504 of 727), 100 at random (as the first run). 50-build
subsets first: 0.64 / 0.58 GB. Run under `ulimit -v 8 GB`, nice 19, next to r3-302.
