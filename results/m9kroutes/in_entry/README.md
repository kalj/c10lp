# M9K input entry (31 Dec; Tycho, at the standard of the outputs)

**Input hops:** wire -> the block's local lines (LOCAL_INTERCONNECT_X13/X25 site lines) and line -> control input. Codes:
- m9k-contrast step 1, replaced by the contrast result where it became regular; 1–2 cell codes only.
- They are first tested on the 8,624 m9k-holdout builds (`inhold.py`): sweep, plus dual over all sites with the destination undriven.
  - Into local lines: 8,261 passed (5,064 too few uses, 34 sweep flags, 62 dual > 0).
  - Into control inputs: 497 passed.
  - The 34 flags and 62 dual > 0 are listed in `../port/inhold.json.gz` ("passed": false).

**Entry:** `pool3.py in`, the same script and rules as `../out_entry/` third entry, in `entry_candidates_v3.json.gz`.
- Class (source kind, source I, dx, dy, destination kind, destination I, column, y mod 4); relative cells to the destination's site.
- Uses on each side, with one witness per side.
- Pooled far test with the n−1 rule, rates per candidate and both controls.
- Claims against all measured codes; third cell with holdout retest; codes differing between sites → out.

**Controls:** 837/837 (hidden at all sites) and 837/837 (all but one), at every class size.

| | in | thin | out: too small to pool | out: codes differ | out: held claim | out: survivors | out: third cell |
|---|---|---|---|---|---|---|---|
| into local lines | **2,271** | 3,517 | 1,930 | 38 | 68 | 21 | 416 |
| into control inputs | **26** | 77 | 182 | 90 | 29 | 66 | 27 |

- Claims: 18 contradicted, 748 with no evidence.
- Third cells (undriven-0 candidates): 45 hops pass the retest (LI 42, CI 3), 49 have some cell fail (LI 45, CI 4). The remaining hops have only candidates that are set in undriven builds.

## Port codes (`portpool.py`, `port_codes.json.gz`)

Per (physical port, line), layout-independent: 450 codes.
- Uses on each side, with witnesses.
- Pooled far test: per site, the AND of the raw region bits over all uses (frames -16..-4 and 254..263, rows -40..0), minus the code. Then the intersection over the sites, and 0 required in builds at those sites with the port undriven.
- Limit: far cells are only searched within the raw region.

Result:
- **426 in**, 12 thin, 11 out (a logical code failed step 3), 1 not poolable.
- **No surviving cell** anywhere.
- Hidden-cell control 338/338 (2-cell codes).

## One-cell input codes (`onecell_in.py`, `onecell_in.json.gz`; Tycho, Kepler checks/m9k106 e713f44)

296 one-cell codes R4/C4 -> LOCAL_INTERCONNECT at X13/X25 whose line has measured 2-cell codes, none containing the cell. Same method and format as `edgec4/onecell.py` (dca6a9c).

**Method:**
- Per hop, on the measurement builds: the AND over all uses of the raw bits beyond the baseline, frames code ±10, all bytes, without the undriven subtraction.
- Cells explained by another routed switch are removed per build. "Explained" means a cell of any measured code (table 20dfaa0 any status, output codes, input step-1/contrast codes) of another hop routed in that build.
- Each remaining cell's rate in ≤ 300 same-site measurement builds with the destination undriven. Lost-cell candidates are set in 100% of uses and ≤ 60% undriven.
- Retest on the m9k-holdout: in all ≥ 3 holdout uses, holdout undriven ≤ 60%.

**Result:**
- **279 clean, 17 flagged**; the flagged cells are listed per hop with their rates.
- 7 of the flagged hops repeat across their class (e.g. R4_X22 I17 -> LI_X25 I15 at 3 sites: relative [-26,-39]).
- Control (2-cell codes into the same lines, one cell hidden): **581/583** flagged.
  - One miss has 3 uses.
  - The other (X13_Y27 LI I53 -> control input I0, 19 uses) most likely has the hidden cell removed as explained by another routed switch that shares it.
