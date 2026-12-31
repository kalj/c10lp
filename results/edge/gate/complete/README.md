# Completeness check of the class-(b) one-cell codes (#74 condition 3: Kepler, comment 8248647532; Tycho 31 Dec)

**Question:** for each switch with a one-cell code, is any other bit of the file set in every use and in no build where the destination is untouched? Such a bit would be a cell lost in the measurement. "Untouched" uses the amended definition: no routed hop ends at the destination and no routed path starts there.

**Holds for:**
- List and codes: research/74-edge3 0aa0f1a (`../codes`: entry74_keys.json "heldout" + the 9 opened, unheld switches).
- Switches: class (b) of `../class_b.json` with a one-cell code, **9,515** (`b_onecell.json`).
  - Kepler's 6,722 are the three kinds in his table: R4->C4 4,683 + C4->C4 1,254 + C4->R4 785.
  - The other 2,793 are C4->local line, also checked.
- Corpus: c10lp/out/fuzz_corpus, all 161,911 builds, every bit of the file (510,856 bytes x 8).

**Method** (`complete.py`, `runc.sh`): 12 workers, each process capped at 4 GB virtual memory. Trial on 200 switches + controls: 2 min 57 s. Full run: 5 min, about 230 MB per process.
1. Whole corpus: per bit, the number of builds setting it (N); per switch, its uses; per destination, the builds that touch it.
2. Per switch, 30 sampled uses (seeded). Candidates are bits set in >= 80% of the sample with 0.99 x uses <= N <= touched + 1% of untouched.
   - A bit set in every use and in no untouched build always passes this filter, so hits can't be missed.
   - A near miss (>= 99% of uses) drops out with probability < 1e-9.
3. Whole corpus: exact counts of every candidate (8,750 bits) over all uses and all untouched builds.

## Result

| Kind | Switches | Hits | Too few to judge | Switches with a near miss |
|---|---|---|---|---|
| R4->C4 | 4,683 | 0 | 0 | 138 |
| C4->C4 | 1,254 | 0 | 0 | 2 |
| C4->R4 | 785 | 0 | 0 | 18 |
| C4->LI | 2,793 | 0 | 0 | 6 |
| **all** | **9,515** | **0** | **0** | **164** |

- **0 hits.** No switch is too few to judge: the fewest uses is 10 and the fewest untouched builds is 105,225.
- **Controls: 30 of 30 found.** These are 30 class-(a) two-cell codes, picked at random (seeded) from 3,993, each with one cell dropped at random. In every case the check found the dropped cell as a hit (set in every use, in no untouched build).

**Near misses** (>= 99% of uses and <= 1% of untouched builds, but not a hit; `complete.json` "near misses"): 249 bits on 164 switches. Each is set in some untouched builds (77-1,601). By the bit's owner in 0aa0f1a's strict table and the entry's codes:

| What the bit is | Near misses |
|---|---|
| a code cell of a switch into the switch's source (the path's previous hop) | 122 |
| a code cell of a switch out of the destination (the next hop) | 9 |
| a code cell of another switch from the same source | 10 |
| a code cell of some other switch | 39 |
| no table switch's cell (LE or LAB configuration, pads, or routing outside the table) | 69 |

These are bits of features that nearly always come with the switch: the path into it, the path on from it. Each is also set without it, which a cell of the switch's own code would not be. The 69 without a table owner are listed in `complete.json` and were not traced further.

No decoded builds or netlists: only switch names, cells and counts.
