# Drivers into the C4 Y0 wires of the 2,449 C4 Y0 -> LI Y1 entry candidates (#74 / #84). Step 1: overlap (benny, 31 Dec ~00:00)

The 2,449 "in" hops start on **1,337 C4 Y0 wires**. Drivers into them were taken from the hops shown to exist
(c10lp-m9kh/out/exists_hops.json.gz, 214,042 build records). Table export at 20dfaa0:

| Driver kind | Status | Hops |
|---|---|---|
| R4 | not priced (no code) | 11,209 (+247 not in the table) |
| C4 | not priced | 2,834 (+88) |
| LE_BUFFER | not priced | 1,907 (+140) |
| LE_BUFFER | **code, "not measured"** | **1,269 (695 wires)** |
| R24 | not priced | 625 (+20); 29 "measured here (correlation)" |
| C16 | not priced | 306 |
| LE_BUFFER | "not: code outside its mux block" | 25 |

These are close to Tycho's counts (1,322 / 708 wires, master). The difference is presumably the table version.

**Overlap of the 1,269 with the 1,466 replicated switches** (`../border-probes/replication/`):

| Replication verdict | Hops |
|---|---|
| confirmed (right code, no far flag) at the bar (≥ 12 honoured, 6 controls) | **44** |
| confirmed, below the bar | 86 |
| far flag | 2 |
| far side undecided | 1 |
| not among the 1,466 | 1,136 |

`step1_overlap.json` lists the 130 confirmed, with honoured builds (7–16), builds and controls.

## Steps 2–4: R4 / C4 → C4 Y0 driver codes from the corpus, held out by halves (benny, 31 Dec 00:00–00:20)

**The split was fixed before measuring**, by md5 of the build name (first byte even = half A, odd = half B):
- half A, 81,174 builds: measurement only;
- half B, 80,737 builds: sweep and dual only.

No new builds were made.

**Measurement** (`c4drv.py`, codes in `codes/`):
- Per hop: up to 200 half-A uses, minus 300 half-A builds where the destination wire is undriven, baseline removed.
- Window as for the LI hops: nearest LAB column left of the destination to the end of the nearest one right, unrolled rows 0–373.
- Then ownership subtraction: cells a certified PIP into another destination owns (table 20dfaa0); 210 cells removed.
- 10,666 hops measured, **7,244 with ≥ 10 half-A uses**: 2,780 one-cell, 4,346 two-cell, 96 three-cell, 19 four-cell, 3 empty.
- Time: 4 min for 40 columns (X11 pilot: 24 s).

**Far cells (step 3)**, over the full frame range (all frames, all rows; up to 60 uses vs 300 undriven):
- 109 hops have a cell set in every use and in no undriven build that is not in their code.
- They stay out (105 R4, 4 C4). They are listed per hop ("far cells").

**Class codes** (`c4chk.py`):
- Key: (source kind, source I, destination I, dx, dy, destination x mod 8, destination column is a LAB column), using the two-site rule.
- Relative frames count from the destination column's first frame (or, for a non-LAB column, from the end of the LAB column left of it).
  - A first version counted from the window's left edge, which moves with the neighbour's width. It placed 7 class codes off the die and grouped many classes wrongly.
- Groups: 6,753 class code = own code; 348 class code differs from own; 3 own code empty; 140 two-site classes without a code.

**Sweep + dual on half B** (`corpus_check_halfB.json.gz`):

| | pass | flag | too few |
|---|---|---|---|
| sweep, class codes | 6,826 | 266 | 12 |
| — class code = own code | 6,724 | 19 | 10 |
| — class code ≠ own code | 99 | 247 | 2 |

| dual max k/K | 0 | (0, 0.1%] | (0.1%, 1%] | (1%, 10%] | no live cell |
|---|---|---|---|---|---|
| hops | 6,860 | 93 | 134 | 15 | 2 |

- **Where the class code differs from the hop's own, the class code mostly fails** (247 of 348).
  - The hop's own code, tested beside it for information only, passes the sweep with dual 0 for 222 of those.
  - So for these drivers the class key misses a feature of the code. Those hops stay out under the class rule.

**Controls**
- A: 44/44 seeded sweep codes (one cell moved one frame) flagged.
- B: 12/12 seeded dual codes > 1%.
- C (`ctlc.py`, `ctlc.json`): 20 codes with one real cell removed. The full-range check on half B found the removed cell 20 of 20 times and nothing else for those 20.
- First checker run (`check_first_run.log`): identical counts, but it failed writing its JSON.

**`entry_candidates.json.gz`** (`entry.py`). Per hop: the class code, own code, far cells, class sites, half-B uses, sweep, dual, and "in" or the first reason it is out:

| Reason | R4 | C4 |
|---|---|---|
| **in** | **4,788** | **1,894** |
| fewer than 10 half-A uses (not tested) | 3,005 | 417 |
| far cells | 105 | 4 |
| no class code (two sites) | 130 | 8 |
| fewer than 3 half-B uses | 9 | 2 |
| sweep flag | 177 | 87 |
| dual k > 0 | 35 | 5 |

**Coverage:** of the 1,337 C4 Y0 wires the 2,449 LI-hop entry candidates start on, **1,155** have at least one "in" R4 or C4 driver.
