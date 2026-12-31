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

## Third entry: pooled far test v3 (`pool3.py`, `entry_candidates_v3.json.gz`; Kepler #106 8239712615, Tycho 31 Dec)

Changes from the second entry:
1. **n−1 rule.** A candidate is a cell in the AND of a site's uses at ≥ max(2, n−1) of the n sites of the class, not all n.
   - v2 also required "at least 3". That made a cell missing at one site of a 3-site class unfindable, and the all-but-one control was lost in exactly the 41 three-site classes. Hence 2.
2. **Rates per candidate**, listed under "always set (n-1 rule) with rates":
   - rate in builds at the class's sites with the destination undriven;
   - rate with the destination driven by another source.
   - A survivor has undriven rate 0. Its reading is "follows the destination (companion)" or "follows this hop (a third code cell?)".
3. **Claims.** A code cell that is also in the measured code of a hop into a different destination is tested against **all** measured codes (table 20dfaa0 any status, output codes, input step-1/contrast codes), on the claimant's uses with this hop's destination undriven.
   - supported → out; no evidence → held (out).
   - Result: 5 contradicted, 89 claims with no evidence (20 hops held).
4. **Third cell, measurement-only selection with holdout retest** (Tycho):
   - Selection: a candidate from the measurement builds alone (AND at ≥ n−1 sites), set in 0 measurement builds with the destination driven by another source.
   - Such a hop is out as a 2-cell code.
   - Retest on the holdout: the cell is in all holdout uses, and 0 with another source and 0 undriven.
5. **Classes whose codes differ between sites** → out.

**Controls:** at every class size, a hidden cell comes back. Both controls 608/608:
- hidden at all sites;
- hidden at all sites but one.

**Verdicts:**

| Verdict | Hops |
|---|---|
| **in** | **1,613** |
| thin | 521 |
| out: third cell | 1,071 |
| out: surviving cells | 607 |
| out: class too small to pool | 146 |
| out: fewer than 3 holdout uses | 49 |
| out: held claim | 20 |

**Third cells** (the selection rule taken literally: set in all uses, 0 with another source):
- 563 of the 1,071 hops have only candidates that are set in undriven builds, so they cannot be cells of the hop's own code.
- Of the 508 hops with an undriven-0 candidate (measurement), all candidates pass the holdout retest for 188 and some fail for 320.
- By destination kind (pass / some fail): LI 169 / 275, R4 8 / 38, C4 11 / 7.
- The retest discriminates. Failing cells: 413 set undriven, 84 set with another source, 69 both, 67 not in all holdout uses, 31 combinations.
- Example, q8 at X25 y mod 4 = 0, I8 -> LI_X26_I18: two cells, [285,-39] and [295,-39], selected on measurement alone at all 7 sites. Holdout: 39/39 uses, 0/20 with another source, 0/768 undriven: **pass**. It is a 3- or 4-cell code.

**Kepler's 8 classes with a cell beside the code:**
- 3 classes: nothing near the code at ≥ n−1 sites once all uses (measurement + holdout) are ANDed. The cell is missing in some uses, so it is not a code cell.
- The other 5: the near cells are set in 2–37% of undriven builds, so they are shared with other muxes.
- 3 of the 8 classes are out anyway on third cells.

**q8 over R4_X22_I18 (plan, not run):**
- The survivor [-27,-2] is the code of I4->R4_X21_I17, which is routed in all 142 uses.
- Plan: forced 9x512 builds at the 7 sites with q8 over R4_X22_I18 and q4 elsewhere, 10 measurement + 10 holdout per site (140) + 14 controls = 154 builds.

## Output contrast and fourth entry (`contrast/`, `entry_candidates_v4.json.gz`; Tycho 31 Dec)

**Builds** (`contrast/outc.py`). Per missing output (step 5c: 37 sites, 9x512 / 9x1024), the 2 best candidate hops from its buffer: 90 hops. Forced fits (`rcfforce` via `m9kc-run/pilot.py run`) on measurement bases with the hop routed:
- **P:** every companion (other outputs of the block routed in ≥ 90% of the hop's uses, else ≥ 50%) moved to another target; the hop stays.
- **Qu:** the hop moved, the new route avoiding its destination.
- **Qo:** the hop moved to a random other target.

Bases alternate between a measure side and a test side (separate builds).

**Pilot** (3 sites, 522 builds): 522/522 honoured. **Full run:** 7,048 builds in 30 min, **7,048/7,048 honoured**; no bitstreams kept in git.

**Verdicts** (`contrast/outca.py` counts, `contrast/outcv.py` verdicts). Per cell and side:

| Verdict | Meaning |
|---|---|
| companion | clear in some build with the hop |
| follows the destination | set with the hop AND in every ≥ 3 builds with the destination driven by another source, ≥ 2 distinct sources on that side |
| code cell | always with the hop, 0 in ≥ 3 builds with the destination undriven |
| shared? | always with the hop, but also set with the destination undriven |
| undecided | too few builds |

- Both sides must agree.
- Hop verdicts:
  - "two-cell code": every candidate is a companion or follows the destination, and both code cells are set in every build with the hop.
  - "third cell": a candidate is a code cell.
- Control: the hops' own code cells: 62 code cell, 114 undecided, 4 disagree, **0 companion / follows the destination**.

**Cells (candidates):** 341 companion, 291 follows the destination, 32 code cell, 482 shared?, 128 disagree, 29 undecided.

**Hops (90):**

| Verdict | Total | By destination |
|---|---|---|
| two-cell code | **50** | LI 44, C4 4, R4 2 |
| third cell | 20 | all R4 |
| shared cell (not separated) | 8 | |
| undecided | 12 | |

**Fourth entry:** v3, plus the two-cell hops with ≥ 10 contrast builds with the hop on each side that meet the first entry's conditions (holdout sweep, dual 0, no untested claim, equal codes).
- **42 admitted → 1,655 "in"**.
- Not admitted: 8 with < 10 contrast builds on a side.
- Field "contrast (31 Dec)" on every tested hop; "admitted by" on the admitted ones.

## Fifth entry (`entry_candidates_v5.json.gz`; Tycho's review of v4)

**v4 admitted too early.**
- `outca.py` v1 read only the n−1 always-set cells as candidates. It left out the surviving and third-cell lists where those weren't also n−1 cells.
- So 19 cells that had kept admitted hops out had no verdict. Mostly q8 I8 -> LI I18 of the next LAB, [285,-39]; also X13_Y18 / X13_Y2 I7 -> I14.
- The cause was the reader's cell list, not the frame region. `outca.py` v2 reads every surviving and third cell.
- New rule: no verdict on a cell means the hop stays out.

**Top-up** (`plan_outc_topup`): the 15 undecided or short hops that serve a missing site, up to 60 bases, new seed, earlier fits skipped. **1,807/1,807 honoured.** Merged with the full run (`outc_merged_*`).

**The 19 cells:** all "follows the destination". Set in every build with the hop (12–15 per side) and in 30/30 per side with another source; no build had the line undriven. Counts per cell are in `outc_merged_verdicts`.

**Direct test of "follows the destination"** (`onward.py`, `outc_onward*`):
- The forced refits keep the base's placement, so in the contrast builds with another source the line still feeds the base's onward input.
- In the measurement builds the onward input varies. There, e.g. q8 X25_Y4 [1470,14,6] / [1480,14,6] are clear in 18/18 builds with another source.
- Reading of the 318 destination-following cells:

| Reading | Cells | Meaning |
|---|---|---|
| onward switch | 237 | set with another source when the onward input is the base's; clear with another source in measurement builds |
| line | 31 | set with every other source in the measurement builds too |
| not determined | 50 | < 3 measurement builds with another source |

**Admission (v5):**
- Every candidate cell must be a companion (clear in a build with the hop) or an onward-switch cell, on both sides.
- The code cells must be set in every build with the hop.
- ≥ 10 contrast builds with the hop on each side, plus the first entry's conditions.
- "line", "not determined", "shared?" and "disagree" keep the hop out. The line cells wait for Tycho's check against certified switches in identical designs.
- Result: **28 admitted → 1,641 "in"**.

**Readiness (step 5e):** **39/56** for both layouts.
