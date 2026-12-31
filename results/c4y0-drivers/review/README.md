# c4y0-drivers: review fixes (#74, Kepler comment 8237927009; findings checks/74 a3f608e) — benny, 31 Dec

Everything here is on existing builds: the corpus of 161,911 builds; codes measured on half A, checks on half B (md5 split).

## 1. Ownership again after the class step (`c4chk3.py`)

After the class code is placed, cells owned by a certified PIP into another destination are removed again. This affects **3 hops**:
- `C4_X5_Y4_N0_I23->C4_X5_Y0_N0_I45` loses (245,238,7);
- `R4_X6_Y4_N0_I31->C4_X6_Y0_N0_I42` loses (280,242,7);
- `R4_X7_Y4_N0_I14->C4_X6_Y0_N0_I42`: its class code became empty.

All 3 are out. The rest of the half-B check is as before: sweep 7,188 / 41 / 12, controls A 44/44 and B 12/12 (`chk3_summary.json`).

The same run also finds **79 hops** whose class code holds a cell in the code of an "in" local-line candidate `d -> LI` (Kepler listed 1). They are out; see 3(b).

## 2. The shared cells at X5 I23/I45 and X6 I22/I42 (`review2.py`, `item2.json.gz`, `item2_certified.json.gz`)

The shared cell's state by which wire of the pair is driven, over the whole corpus (up to 2,000 builds read per case):

| Pair | only I23/I22 driven | only I45/I42 driven | both | neither |
|---|---|---|---|---|
| X5 I23 / I45, cell (245,238,7) | 465 builds, set in **0** | 6,982 builds, set in 813/2,000 | 4, set in 0 | 154,460, set in 0/2,000 |
| X6 I22 / I42, cell (280,242,7) | 3,984 builds, set in **0**/2,000 | 2,340 builds, set in 35/2,000 | 29, set in 2 | 155,558, set in 0/2,000 |

- **No pair is one-directional.** Neither wire feeds the other, and they are not two names for one wire.
- Along the row, no pair (I, I+20) or (I, I+22) in any column has one wire that is never driven without the other (≥ 20 builds). In total: +20 has 773 pairs driven together somewhere and 96 never; +22 has 465 and 87.
- The certified owners are `LE_BUFFER_X5_Y4_N0_I31->C4_X5_Y0_N0_I23` and `LE_BUFFER_X7_Y4_N0_I30->C4_X6_Y0_N0_I22`, "measured for its class", with 0 uses in the corpus.
  - The candidate hops have the cell set in every use: 2,693/2,693 and 28/28.
- **Second correction (Tycho, 31 Dec, later): the certified LE_BUFFER -> I23 / I22 codes are NOT right. One switch has two names.**
  - The model gives LE_BUFFER_X5_Y4 I31 -> C4_X5_Y0 I23 and -> I45 the same two cells; likewise LE_BUFFER_X7_Y4 I30 -> C4_X6_Y0 I22 and -> I42.
  - "Used in 265 identical designs" came from decoded files, where one pair of cells is read as both names. In every such design only I45 / I42 leads onward, so the cells belong to LE_BUFFER -> I45 / I42, and I23 / I22 are ghosts.
  - A third case: LE_BUFFER_X7_Y5 I30 -> C4_X6_Y1 I23 (real destination I59).
  - Tycho has put all 3 on hold and is fixing the evidence rule.
  - The 3 row-0 candidates these blocked (C4_X5_Y4 I23 -> I45, R4_X6_Y4 I31 -> I42, R4_X7_Y4 I14 -> I42) can come back if they pass the other checks. This entry still lists them as out; they are re-evaluated with the next entry run.
  - My first reading ("the class-measured LE_BUFFER code is suspect") was right. The intermediate note ("a cell shared by two switches") is withdrawn.
- My table above tested the owner's **destination** (I23 / I22 driven by any source), not the owner PIP itself. "0 of 465" was driven by other sources and says nothing against the LE_BUFFER code. An owner must be tested through its own uses.

## 3. (a) Uncertified table PIPs claiming a cell (`review3.py`, `item3.json.gz`)

Kepler's 279 + 21 hops give 500 (hop, cell, PIP) claims by 221 uncertified PIPs. For each PIP P: every corpus use of P (all 161,911 builds) where the hop's destination d is undriven, and the cell's state there.
- **493 claims: the cell is CLEAR in every such use**, so P's model code is contradicted at that cell. Use counts per claim are in the file; 385 claims have ≥ 100 uses.
- 7 claims: no use of P with d undriven (no evidence).
- By PIP: **218 contradicted, 3 no evidence, 0 supported.** The list per PIP with counts is in `"(a) per uncertified PIP"`.
- **Falsification check** (`strictcheck.py`, `strictcheck.json`; rerun with Tycho's onward rule: a listed switch counts as used only if its destination wire also has an onward switch in that design). No contradicted PIP is used in any certified, bit-identical design.
  - Coverage: 0 of 218 (row 0) and 0 of 299 (rows 15/20), over 33,510 distinct such designs from 5,990 strictval files.
  - The rule on the two-name switches:

| Switch | listed in designs | with an onward switch |
|---|---|---|
| LE_BUFFER_X5_Y4 I31 -> C4_X5_Y0 I23 | 271 | **0** |
| LE_BUFFER_X5_Y4 I31 -> C4_X5_Y0 I45 | 291 | 291 |
| LE_BUFFER_X7_Y4 I30 -> C4_X6_Y0 I22 | 2 | **0** |
| LE_BUFFER_X7_Y4 I30 -> C4_X6_Y0 I42 | 2 | 2 |

- These are candidates for a correction of the model (to Kepler via Tycho). Until that is agreed, the 300 hops stay out with reason "held: an uncertified table PIP claims a class-code cell".

## 3. (b) Cells shared with an "in" local-line candidate (79 hops, 93 claims)

| Driver used without the LI hop | LI hop used without the driver | claims |
|---|---|---|
| never | cell always set | 56 |
| cell sometimes clear (the 33 hops are sweep flags anyway) | cell always set | 33 |
| cell always set | cell always set | 4 |

The cell belongs to the LI hop: it is set in every LI-hop use without the driver. In 56 claims the driver occurs only together with the LI hop, so the corpus cannot separate the two. The 79 stay out.

## 4. Far cells on half B (`farB.py`, `item4_farB.json.gz`)

**Method:** for every tested hop with ≥ 3 half-B uses (7,229):
- AND over **all its half-B uses up to 1,000** (seeded sample above), whole frame range, baseline removed;
- each cell set in all uses and not in the final code: count of 300 half-B builds with d undriven where it is set.
- far = 0/300; near miss = 1–3/300 (≤ 1%).

**Result:**
- 236 hops have far cells.
- 260 have near misses only.
- 6,733 are clean.

Far cells on half B put a hop out. Near misses are listed per hop and do not change the verdict: 183 "in" hops have one.

## Entry v3 (`entry3.py`, `entry_candidates.json.gz`)

The new rules:
- "in" needs **≥ 10 half-B uses**; 3–9 is **"thin"**;
- far cells on half A or half B: out;
- the 3 ownership hops, the 79 local-line overlaps and the 300 held hops: out;
- Quartus-refused hops: out (none here).

| | R4 | C4 | total |
|---|---|---|---|
| in | 4,292 | 1,746 | **6,038** |
| thin (3–9 half-B uses) | 402 | 70 | 472 |
| held (uncertified PIP claim) | 155 | 145 | 300 |

The other reasons are in `counts` (was 7,010 in at 87d5927). The edge rows (15/20, 1, 26–28) get the same rules.
