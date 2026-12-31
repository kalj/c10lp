# M9K output entry (#106; Tycho, 31 Dec) — benny

There is one record per M9K output hop (M4K_BUFFER -> R4 / C4 / local line): the 7,220 of `m9k_codes_out_own.json.gz`, measured on the 17,248 measurement builds. The format is the edge entry's. Script: `outentry.py`.

## Fields

- **class code:** the tested code (m9kholdout.py: 2-cell, ≥ 10 measurement uses, class code = the site's own, after ownership; 4,036 hops). Other hops are out with "no tested code".
- **half-A uses / half-B uses:** uses in the measurement builds / in the 8,624 m9k-holdout builds.
- **existence:** builds in which Quartus routed the hop, measurement and holdout counted apart, with one build name each as a witness.
- **sweep:** on the holdout (from m9kholdout.py); "uses with all cells set" is recounted here.
- **dual:** at the hop's own site, as in the holdout verdicts (K about 80–150), and over the holdout builds of **all sites** with the destination undriven (**K ≥ 8,399**). The verdict uses the all-site dual.
- **far search on the holdout:** AND over all holdout uses, whole frame range, baseline removed. Each cell not in the code is counted over up to 2,000 all-site builds AND over the same-site builds, both with the destination undriven. far = 0 in both; near miss ≤ 1% in both.
  - v1 (`far` over all sites only) was wrong: other sites' builds lack the hop's own block, so its layout and port cells came out "far" for 3,172 hops.

**"in"** needs ≥ 10 uses on each side, sweep pass, all-site dual 0 and no far cell; otherwise "thin" (fewer uses) or out.

## Result

| Destination | in | thin | far cells | no tested code | < 3 holdout uses |
|---|---|---|---|---|---|
| R4 | 638 | 170 | 1,288 | 1,362 | 28 |
| LOCAL_INTERCONNECT | 136 | 21 | 1,529 | 343 | 4 |
| C4 | 12 | 71 | 113 | 1,488 | 17 |
| **total** | **786** | **262** | **2,930** | 3,193 | 49 |

- Sweep and dual are clean for every tested hop: 0 sweep flags, all-site dual 0.
- 139 "in" hops have a near miss.

## The far cells: read with care

On these builds the far test is weak.
- The holdout uses of one output hop are 10–60 builds of very similar ROM designs at one site, so most nets co-occur.
- Of all far cells, **22,713 belong to a known code of another hop** (table 20dfaa0 or the output codes) and **16,893 have no known code**.
- The far test cannot separate a missing cell of the hop from a co-occurring hop here.
- Each hop therefore lists "far cells with a known code of another hop" and "far cells with no known code".

**Verdicts apply the rule as given:** any far cell puts the hop out. If only far cells with no known code counted, **656** of the 2,930 would come back (in or thin).
