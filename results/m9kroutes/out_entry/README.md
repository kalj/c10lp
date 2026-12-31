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

## Second entry: far test pooled over the class (`pooled.py`, `entry_candidates_pooled.json.gz`; Tycho, 31 Dec)

Output codes repeat by class, so a cell of the hop sits at the same relative position at every site of its class. Companions from other placements differ between sites.

**Method:**
- Class key: (source I, destination kind, dx, dy, destination I, column, y mod 4).
- Relative cell: (frame - F[x], plane-unrolled byte - row origin).
- Per tested hop: AND over ALL its uses (measurement and holdout, 25,872 builds), whole frame range, baseline removed, minus its code.
- Per class with ≥ 3 sites (and ≥ 10 uses at the other sites for each hop): the intersection over the sites. Then each surviving cell's rate in builds at the class's sites with that site's destination undriven; a cell survives only at 0.
- A survivor that is a cell of a known code of another hop (table 20dfaa0 or the output codes) is listed as a "tied companion" with that hop. It still puts the hop out.
- Classes too small to pool (121) keep the per-site far test.

**Classes:** 608 pooled.

| Sites in class | no surviving cell | survivors |
|---|---|---|
| 3 | 30 | 11 |
| 4 | 21 | 6 |
| 5 | 28 | 11 |
| 6 | 61 | 12 |
| 7 | 322 | 106 |

**Control:** one code cell per class is hidden (left in the AND); it must come back as a survivor. **608/608** came back.

**Survivors:**
- 926 hops in the 146 classes with survivors, 1–5+ cells each (1: 501, 2: 205, 3: 88, 4: 63, 5+: 69).
- All survivors are tied companions for 559 hops, some for 257, none for 110.
- The tied codes are mostly local-line hops (M4K_BUFFER -> LI, R4 -> LI, C4 -> LI): the output net's next hop, tied to the class.

**Verdicts** (same fields; "far cells (half B)" now holds the pooled survivors; the per-site list stays as "far cells (half B, per site)"):

| Verdict | Hops |
|---|---|
| **in** | **2,113** |
| thin | 832 |
| out: surviving cells (pooled) | 921 |
| out: per-site far cells, class too small to pool | 112 |
| out: fewer than 3 holdout uses | 49 |
| out: no tested code | 3,193 |
