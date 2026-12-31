# edge-c4, rows 15 and 20 (the hole): drivers into and taps out of C4 wires starting in rows 15 / 20 — benny, 31 Dec

The method is c4y0-drivers' with Kepler's review rules built in from the start (#74 comment 8237927009; ../../c4y0-drivers/review/):

| Step | Script | What it does |
|---|---|---|
| Codes | `c4gen.py` | Half A (md5 split). Per hop: AND over up to 200 uses, minus OR over 300 builds with d undriven, baseline removed, window rows ±4 around the destination row. |
| Far check, half A | `c4gen.py` | Full frame range. Up to 60 uses; **C4 → R4 taps: all uses up to 400** (Tycho). |
| Class step and half-B check | `edgechk3.py` | Class key (source kind, source I, destination kind, destination I, dx, dy, **destination row**, x mod 8, LAB column, **frame width**), so classes are across columns at one row only. Then sweep + dual on half B; ownership again after the class step; local-line and uncertified-PIP claims recorded. Each hop's own code is tested wherever it differs from the class code (`own code on half B`). |
| Far check, half B | `farBe.py` | All uses up to 1,000; far = 0 of 300 undriven builds, near miss = 1–3 (listed only). |
| Uncertified-PIP claims | `review3e.py` | Uses of the claiming PIP with d undriven; the cell's state there. |
| Entry | `entry3e.py` | "in" needs ≥ 10 half-B uses; 3–9 is "thin". The hop must be in the routed list itself (exists_hops `routed`; all are). A hop Quartus ever refused is out (none here). |

**Counts of uncertified hops per row** (`counts.json`, before measuring): rows 20 and 15 are the largest, then 1, then 27, 26 and 28.

**Half-B check** (`check_summary.json`):
- 30,254 tests: sweep 30,168 pass / 69 flag / 17 too few; dual 0 for 29,615.
- Controls: A 44/44, B 12/12.
- Ownership after the class step: 0 codes changed. Local-line overlaps: 0.

**Uncertified-PIP claims** (`uncertified_claims.json.gz`): 688 hops, 961 claims by 331 PIPs.

| Outcome | Claims | Notes |
|---|---|---|
| contradicted | 856 | 852 with the cell clear in every use of the PIP with d undriven, 4 mixed |
| supported | 4 | the cell is set in every such use; those hops are out (2) |
| no evidence | 101 | |

**Far cells on half B** (`farB.json.gz`): 30,237 hops; 952 with far cells, 2,441 with near misses only.

## Entry (`entry_candidates.json.gz`)

| Hop kind | in | thin | out |
|---|---|---|---|
| R4 → C4 | 6,251 | 384 | 3,759 |
| C4 → C4 | 4,728 | 90 | 1,294 |
| LE_BUFFER → C4 | 2,676 | 18 | 1,996 |
| R24 → C4 | 556 | 5 | 98 |
| C16 → C4 | 348 | 7 | 59 |
| C4 → LOCAL_INTERCONNECT | 10,006 | 123 | 911 |
| C4 → R4 (taps) | 2,436 | 178 | 5,860 |
| C4 → R24 | 34 | 1 | 79 |
| C4 → C16 | 18 | 1 | 77 |
| **total** | **27,053** | **807** | **14,133** |

- Reasons per kind are in `counts`. "Held" (an uncertified PIP claims a cell, claim contradicted) covers 684 hops, which can come in once the model correction is agreed.
- 2,020 "in" hops have a half-B near miss (listed).
- **C4 → R4 taps:** 3,922 are out for far cells on half A. A tap's destination drives onward, so cells of the next hop are set in every use. These hops need a contrast (forced builds) before any decision; the far check is what keeps them out.
- **LE_BUFFER → C4:** 552 dual failures and 716 half-B far cells.
- **Limitation:** hops whose destination is in a non-LAB column get no window, so no code.
