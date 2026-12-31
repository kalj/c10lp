# Why are well-observed exits uncertified in the corner and in row Y20? (Tycho, 31 Dec)

**Sets** (LE_BUFFER -> R4 / C4 exits Quartus used, all 161,911 corpus builds; uncertified = not in the strict table at master 34e4f8d, tables equal to 4bb6da5):

| Set | Used | Certified | Uncertified |
|---|---|---|---|
| corner X1-X3 Y1-Y4 | 1,543 | 721 (47%) | 822 |
| row Y20 X1-X12 | 2,272 | 958 (42%) | 1,314 |
| interior X4-X12 Y5-Y12 | 12,663 | 9,190 (73%) | 3,473 |

The control is a seeded random 2,136 of the interior's 3,473, the same size as corner + row Y20.

**Method:** each switch gets the first thing that blocks it, in certify's own order (`Strict.status`, C10LP_GOALD=1). Three checks are added:
- **The switch model:** for "not priced", which branch of `switchmodel._bits` finds no cells (`notpriced.py`).
- **The class solver:** `classsolve.solve_key` rerun on every class key of the three sets, with the current corpus index and the same code as the real solve (`solvewhy.py`; 3,352 keys).
- **The router's graph:** whether the switch is a nextpnr pip, and how many die switches its key has (`diewalk.py`, the strict walk coverage.py uses).

No switch is left without a reason ("other" = 0).

## Finding 1: most of the gap is switches nextpnr doesn't have

**Most used-but-uncertified exits are not nextpnr pips:**

| Area | Uncertified exits that are not pips |
|---|---|
| corner | 705 of 822 |
| row Y20 | 992 of 1,314 |
| interior | about 3,070 of 3,473 |

- The switch model has no cells for them ("not priced"). The chipdb is built from the model, so the router can't use them.
- **Counted over pips only**, the certified share is 86% in the corner, 75% in row Y20 and 96% in the interior. So the difference is smaller than the 34% / 41% / 58% of the first count. Most of the first count's gap is switches the flow can't route at all today.

## Tables per area (`tables.json`, `reasons.json`)

| Reason | Corner switches | median builds | Row Y20 switches | median builds | Interior (control) | median builds |
|---|---|---|---|---|---|---|
| not priced: the switch model has no cells (not a pip) | 646 (79%) | 21 | 945 (72%) | 169 | 1,599 (75%) | 21 |
| hole rule: class codes don't apply next to the hole | - | - | 325 (25%) | 222 | - | - |
| not measured; solver: no class key | 89 (11%) | 11 | - | - | - | - |
| not measured; solver: several candidate codes (halves disagree) | 29 (4%) | 1,099 | 8 | 154 | 95 (4%) | 243 |
| hold | 26 (3%) | 360 | 11 | 353 | 14 | 2 |
| not measured; solver: class code accepted (not yet in the merged table) | 19 (2%) | 197 | 15 | 15 | 178 (8%) | 8 |
| not measured; solver: fewer than 6 specimens | 4 | 1 | 2 | 2 | 34 | 2 |
| not measured; solver: class failed a check (contradicted by a corpus use) | 2 | 1,063 | 3 | 198 | 11 | 11 |
| not measured; solver: fewer than 3 positions | - | - | - | - | 50 | 10 |
| not measured; solver: no candidate code (empty) | - | - | - | - | 45 | 18 |
| failed a check (mux outlier / cells differ) | 6 | 4-1,573 | 1 | 8 | 7 | 4 |
| refusal (Quartus) | - | - | - | - | 5 | 25 |
| edge numbering guard | 1 | 1 | 2 | 2 | 1 | 1 |
| certify passes; not in the strict table (not a pip) | - | - | 2 | 140 | 97 (5%) | 10 |

**The solver on the not-priced switches' class keys:**

| Area | Solver result | Switches |
|---|---|---|
| row Y20 | fewer than 3 positions | 807 |
| | no model location | 78 |
| | fewer than 6 specimens | 50 |
| | accepted | 10 |
| corner | no model location | 252 |
| | fewer than 3 positions | 178 |
| | no class key | 152 |
| | fewer than 6 specimens | 57 |
| | accepted | 7 |
| interior | no model location | 1,464 |
| | other | 135 |

**Where the switch model finds no cells** (`notpriced.json`):
- Row Y20: 375 C4 drivers going 5 rows down (dy = -5: C4s starting in the hole's top rows), which have no c4drv entry. The rest are R4 drivers with the same offsets that are unpriced in the interior too.
- Corner: 150 C4 drivers in the edge rows (the c4drv "e" keys) are never priced, plus the R4 drivers as above.

**The hole rule in row Y20** (325 switches, 283 of them pips): 214 of the pips have a class code the solver accepts today. All 214 are in `out/reject_manual.json` under Kepler's #51 hold (16 Dec): "a key with 1-2 switches on the die and a +hole / +spine / +sp tag; tagged keys are over-represented among the direct samples' flagged keys (7 of 263 measured vs 5 of 543 untagged)". Each has 1 position and at least 20 uses (210 at least 50).

**Tycho's idea, tested: confirmed, but mostly off the router's graph.**
- In row Y20, 852 keys fail "fewer than 3 positions". 849 of them have specimens at exactly 1 position, with a median of 180 builds per key. The classes are the +hole classes (x0y0+hole, N0y0+hole, ...).
- In the corner, 178 keys fail the same way (167 at 1 position, median 60 builds). The classes are the die-edge classes X1Y1, X1Y2, N0Y1, N0Y2, ...
- None of these keys are in `fewpos_keys.json`: their switches are not nextpnr pips, so coverage.py's walk (which fewpos.py reads) never lists them.

## The 20 most-used uncertified switches (corner + row Y20; `top20.md`)

18 of the 20 are pips: right-going R4 drivers (LE_BUFFER -> R4 one column right) with 2,000-4,000 builds each. Their class keys get "several candidate codes (halves disagree)" from the solver. In row Y20 the hole rule stops them first.

| # | Switch | Area | Builds | Pip | Reason | Solver |
|---|---|---|---|---|---|---|
| 1 | LE_BUFFER_X7_Y20_I25->R4_X8_Y20_I15 | row Y20 | 4,058 | yes | hole rule | halves disagree |
| 2 | LE_BUFFER_X5_Y20_I4->R4_X6_Y20_I4 | row Y20 | 3,994 | yes | hole rule | halves disagree |
| 3 | LE_BUFFER_X2_Y20_I0->R4_X3_Y20_I1 | row Y20 | 3,598 | yes | hole rule | halves disagree |
| 4 | LE_BUFFER_X1_Y2_I4->R4_X2_Y2_I3 | corner | 3,189 | yes | not measured | halves disagree |
| 5 | LE_BUFFER_X1_Y20_I2->R4_X2_Y20_I0 | row Y20 | 3,082 | yes | hole rule | halves disagree |
| 6 | LE_BUFFER_X2_Y20_I8->R4_X3_Y20_I3 | row Y20 | 2,806 | yes | hole rule | halves disagree |
| 7 | LE_BUFFER_X1_Y20_I19->R4_X2_Y20_I6 | row Y20 | 2,792 | yes | hole rule | halves disagree |
| 8 | LE_BUFFER_X1_Y2_I12->R4_X2_Y2_I5 | corner | 2,705 | yes | not measured | halves disagree |
| 9 | LE_BUFFER_X1_Y2_I19->R4_X2_Y2_I6 | corner | 2,489 | yes | not measured | halves disagree |
| 10 | LE_BUFFER_X5_Y20_I8->R4_X6_Y20_I10 | row Y20 | 2,428 | yes | hole rule | halves disagree |
| 11 | LE_BUFFER_X11_Y20_I0->C4_X11_Y16_I12 | row Y20 | 2,405 | yes | not measured | halves disagree |
| 12 | LE_BUFFER_X1_Y20_I14->R4_X2_Y20_I5 | row Y20 | 2,350 | yes | hole rule | halves disagree |
| 13 | LE_BUFFER_X4_Y20_I12->R4_X5_Y20_I4 | row Y20 | 2,333 | yes | hole rule | halves disagree |
| 14 | LE_BUFFER_X3_Y20_I2->R4_X4_Y20_I0 | row Y20 | 2,222 | yes | hole rule | halves disagree |
| 15 | LE_BUFFER_X3_Y20_I8->R4_X4_Y20_I7 | row Y20 | 2,220 | yes | hole rule | halves disagree |
| 16 | LE_BUFFER_X6_Y20_I19->R4_X7_Y20_I10 | row Y20 | 2,159 | yes | hole rule | halves disagree |
| 17 | LE_BUFFER_X4_Y20_I8->R4_X5_Y20_I16 | row Y20 | 2,118 | yes | hole rule | halves disagree |
| 18 | LE_BUFFER_X1_Y20_I17->R4_X2_Y20_I6 | row Y20 | 2,106 | yes | hole rule | halves disagree |
| 19 | LE_BUFFER_X1_Y2_I1->R4_X1_Y3_I14 | corner | 2,053 | no | not priced | no model location |
| 20 | LE_BUFFER_X4_Y20_I29->C4_X4_Y15_I35 | row Y20 | 2,052 | no | not priced | fewer than 3 positions |

## Proposals (numbers only; Tycho owns the tables and Karl decides on entries)

**P1, the largest reason by switch count: not priced (not in the graph).** The candidates are 340 corner + 834 row Y20 switches with at least 20 uses (164 + 605 with at least 100). They need two things:
- **(a) A model entry**, so nextpnr has the pip: the #71 / #78 entry mechanism, with its checks.
- **(b) A certifying code** at their single position: a per-position code measured in the corpus with a held-out half, as #74's edge C4 entry ("measured in the corpus, held out", at least 10 held-out uses).

Up to 1,174 switches, about 1,600 counting the interior. This is the biggest number, but it is a model and chipdb change, so the most work.

**P2, the largest reason among pips: row Y20's hole rule, with #51's hold.**
- Re-measure the 214 held keys with a direct sample, as r3-142 / r3-144 did for #51 (fresh builds and controls, each key at its one position).
- Lift the hold for the confirmed keys, on Kepler's conditions.
- **Gain:** up to 214 switches, all pips with 20 to 4,000 uses. Row Y20's certified share of used pips would rise from 75% to about 92%.

**P3, the most-used switches: "halves disagree" on right-going R4 drivers.**
- Measure each at its own position with the #74 held-out corpus method. There are thousands of uses at one position, so the held-out half is large.
- This covers the pips with at least 20 uses and no refusal or failed check: 86 in the corner, and in row Y20 280 (256 of them hole-rule pips, overlapping P2).

For routing next to the hole and in the corner, P2 then P3 give the most at the least cost.

Read-only work: no Quartus runs, no table edits. The files hold switch names, counts and reasons only (no codes, no bits).
