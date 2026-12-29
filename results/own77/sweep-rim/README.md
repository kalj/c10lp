# #77 / #74: whole-corpus sweep of the release groups (benny, 2026-12-29 evening)

Tables: `checks/own77/export_bits.py` at master 0950dad, exported twice, default and `C10LP_RIM_RULE=0`. Corpus: all
161,911 builds in `out/fuzz_corpus`. Per build that uses a PIP (consecutive nodes of a `.route.json` path), each code
bit is read in the raw `.rbf` (`sweep2.py`). **pass** = used, with every code bit set in every use. **flag** = a code bit
clear in at least one use. **unused** = no corpus build uses the PIP: no verdict, so it stays deferred or held.

| group (file) | definition | size | pass | flag | unused |
|---|---|---|---|---|---|
| `sweep_rim.json.gz` | certified with `C10LP_RIM_RULE=0` but not by default (rim deferral + decision-A holds), codes from the RIM_RULE=0 export | 94,800 | **92,216** | 0 | 2,584 |
| `sweep_onepass.json.gz` | `_held_r3276` reason "released ... on ONE probe pass" (5300c2f's re-hold) | 2,308 | **2,305** | 0 | 3 |
| `sweep_flaws21.json.gz` | the 21 of FLAWS.md (codes from the default export) | 21 | **20** | 0 | 1 (`R4_X34_Y20_N0_I14->R4_X37_Y20_N0_I15`) |

Controls (in every run):
- The 5,688 identical-design-proven rim PIPs (r3-296..300): 5,631 used, 0 flagged.
- 4 seeded wrong codes (`LE_BUFFER_X11_Y{5,15,20,25}_N0_I0 -> R4_X12`, first bit moved one frame): 4 of 4 flagged.

Use counts: the rim group's passes have a median of 119 uses (min 1; 1,530 have fewer than 3). The one-pass group:
median 59 (min 1; 1 has fewer than 3). Each file holds the per-PIP verdict and the use count.

The rerun's power check (`powercheck.py`, 36 of 37 seeded missing cells flagged) is on #74.

**What a pass does and doesn't mean.** A pass means the certified code is never missing a bit in a Quartus build that
uses the PIP. It does not show that the code is complete: a far bit the code lacks would not be seen here. That is the
far-span question, whose old verdicts the #74 rerun refuted.
