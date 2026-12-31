# LE_BUFFER → C4: the source LE's own output select taken out of the code (Tycho 31 Dec; mapping/oselcheck.py f20b367)

**Method**
- `oselstrip.py --full`: for every LE_BUFFER → C4 hop of Y0 (le_r0), row 1, rows 15/20 and rows 26–28, the source LE's osel / osel2 cells (the same function as oselcheck.own) are taken out of its measured code and of its half-A far cells. Column "osel removed".
- Every other hop of the row is kept unchanged in the same run.
- Then edgechk3 (class step, sweep, dual), `farBe_o.py` (= farBe.py, with the source LE's own osel cells never counted as far cells), review3e, entry3e and the mux-block rule.

**Control 1 (removal):** no removed cell is an osel cell of another LE of the same LAB. 0 hops dropped.

**Control 2 (hops "in" today):**
- Every hop of another kind: unchanged.
- LE_BUFFER hops in today: 364 + 112 + 2,673 + 2,716 unchanged.
- 4 changed, all from in to out. Their class code gained a third cell, which dual then flags:
  - LE_BUFFER_X20_Y4_I29 -> C4_X20_Y0_I47
  - LE_BUFFER_X7 / X15 / X23_Y14_I1 -> C4_X6 / X14 / X22_Y15_I1

A first run with only the LE_BUFFER hops (`osel.sh`, tags `<t>o`) changed 184 in-today hops. That came from farBe's undriven sample, which depends on the hop set, and from the mux rule missing the other kinds. Not used.

**Result** (`entry_candidates_<tag>.json.gz`, LE_BUFFER hops only):

| Tag | In | Thin | Out | Newly in |
|---|---|---|---|---|
| Y0 (le_r0) | 429 | 113 | 1,361 | 65 |
| Row 1 | 152 | 19 | 415 | 40 |
| Rows 15/20 | 3,696 | 25 | 969 | 1,023 |
| Rows 26–28 | 3,571 | 45 | 457 | 855 |
| **Total** | **7,848** | **202** | **3,202** | **1,983** |

These hops are not part of ev2's entry; they go into the next one. They still need the companion scan and rate test like the others.

## The 1,983 newly-in hops: companion scan and rate test (Tycho 31 Dec)
1,680 of the 1,983 are already in master's released table with exactly this code. 303 are new codes.

**Companion scan** (`new_hops_companions.json.gz`; 161,911 builds; verdict2):

| Hop verdict | Count |
|---|---|
| own by variation | 1,908 |
| own | 75 |
| companion's | **0** |
| undecided | **0** |

The 75 own hops each have one onward companion; the cell is clear in at least 10 builds with the companion but not the hop. Control, run alone (`new_hops_companions_control.json.gz`): rd270156's hop is companion's, (923,85,7) set in 2,091 of 2,091 builds with the onward switch.

**Rate test** (`new_hops_ratetest_judge.log`; the released codes from master 0519121 and ev2's 29,461 entry hops as the other drivers): all 1,983 used ≥ 10 times and as coded; every cell "0 or 1"; **0 mixed**.
