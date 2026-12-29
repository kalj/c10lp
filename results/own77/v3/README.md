# own_design.py v3 (checks/77 4e77979) at master 1ca2d34 (benny, 2026-12-29 ~23:10)

Findings only: counts, PIP names, bit positions. No set-bit lists of builds.

| File | Run | Time / peak RSS |
|---|---|---|
| `j3_corpus` | `--judge judge_cands.json` over all 161,911 corpus builds, raw bits | 16 s / 0.41 GB (5,000-build subset first: 3 s / 0.41 GB) |
| `f3_raw500` | the 500 builds, unfiltered, `--baseline` (lo_quartus_0000, 44,369 bits) | 51 s / 1.85 GB |
| `f3_seeded500` | same, table with the 3 seeded bits dropped | 53 s / 1.85 GB |

- `judge_cands.json`: the 263 certified A1 candidates of `findings_v2_filt500`, plus the 2 seeded bits that v2 named.
- The judge's input was reduced exactly to what `judge()` reads. Per build: PIPs into the 249 candidate destinations, and the 254 candidate bits set beyond the baseline in the raw .rbf.
- Table: `export_bits.py` v3 at 1ca2d34, with 215,144 PIPs validated.
- Everything ran under `ulimit -v 8 GB` at nice 19, next to r3-302.
