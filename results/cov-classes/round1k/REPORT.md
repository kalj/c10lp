# Round of 1,000: report (2 Jan 16:20; counts and PIP names only)

Corpus checks all done 16:15:04 (cc.done). Scripts written before any v2 / v3 output was read: report2.py fc2e8663, chain.py 81760093, chain_tile.py 0893ec68. Full outputs: report2.txt, chain_frozen.txt, chain_tile.txt.

## Frozen (old anchors) vs tile (new anchors)
| | frozen cov | tile covt |
|---|---|---|
| PIPs checked (v3) | 10,483 | 15,765 |
| agree | 9,739 | 14,791 |
| undecidable (companion) | 704 | 769 |
| no box | 22 | 184 |
| unexplained bit | 17 | 20 |
| predicted bit off | 1 | 1 |
| COVERED (chain, v3) | 9,664 | 14,716 |
| classes measured / two positions / disagreement | 648 / 7 / 345 | 993 / 7 / 0 |

- The frozen and tile predictions are identical on every PIP both predict (10,483 checked by both; prediction differs 0). The tile version adds 5,282 PIPs, the 345 classes that the frozen anchoring called "disagreement" (gap group (b)); on them tile v3 says agree 5,052, no box 162, undecidable 65, unexplained bit 3, predicted bit off 0.
- So the frozen control can't show a wrong anchor through v3: where the anchors differ, the frozen version makes no prediction at all (its classes disagree between positions). The evidence for tile anchoring is that those 345 classes become consistent (993 measured) and their 5,282 PIPs pass v3 as well as the rest (95.6% agree vs 92.9% for group (a)).
- Frozen control done as planned; nothing in it speaks against tile anchoring.

## v3 cases (tile) and their state
- 21 rejected: 1 predicted bit off, 20 unexplained bit; all listed in report2.txt and case4/README.md.
- Predicted bit off (C4_X3_Y7_N0_I12->R4_X4_Y10_N0_I15): explained. The bit is set in the reference design, so the index hides it; read raw it is set in 76/76 routing builds (case4/README.md). Now "hidden bit".
- Unexplained bit: 17 explained by another routed PIP; 3 left (C4_X19_Y2_N0_I17->R4_X20_Y5_N0_I4, C4_X31_Y2_N0_I14->R4_X32_Y5_N0_I14, C4_X35_Y15_N0_I11->R4_X32_Y17_N0_I32), under probe at their own positions (case4-run, started 16:14:56).
- Hidden bits in both directions: 20 PIPs have a reference-set cell in their box; 0 missing bits (hidden/README.md).
- Tycho: reuse of C4->R4 stays stopped until the probe has answered on the 3.

## Chain (tile, v3)
pool 15,880 -> key two positions 112 out -> hole 85 apart -> fewer than 2 corpus builds 508 -> no certified PIP into v 163 -> v3 not agree 296 (undecidable 292, unexplained 3, predicted off 1) -> COVERED 14,716 (stricter build count 14,620). With the hidden-bit verdicts in the records: 14,697 (hidden/README.md). v2 and v3 give the same COVERED (3 PIPs differ: undecidable in v2, unexplained in v3). The extra line 24064081 doesn't change it. Audit (one PIP per key): equal 298, class two positions 2.

Not a table entry, not a certificate.

## Anchor control with known-wrong predictions (Tycho 2 Jan ~16:30; shift.py 6b74da72, run 16:27-16:41)
- A random 1,000 of group (b)'s 5,282 PIPs (seed 20270102; all 5,282 would have taken over an hour beside gapx B). Each got the shifted prediction the frozen rule would make: its class's answer at one learning position with another column distance (seed "PIP|20270102"), relative to that position's old anchor (v's tile), placed at the PIP's old anchor. All 1,000 differ from the tile prediction. Hashed before the check: ctrl/key/PRED.json eb1881eb41f70447, ctrl/sample.json 77de33a41dc2ea80.
- cconf3.py 01da54bf unchanged on ctrl/ (824 s, 11.7 GB; cconf3.json efd89cc9be077e88). Pass rule, fixed before the run: of the PIPs where tile v3 said "agree" to the right prediction, v3 must reject at least 95% of the shifted ones.
- Result: all 1,000 shifted: predicted bit off 965, no box 35 (the same 35 tile v3 has no box for), accepted 0. Of the 948 with tile v3 "agree": rejected 948 (100%, all "predicted bit off"), accepted 0. Passes.
- So v3 tells the two anchors apart on these PIPs: a prediction placed with the wrong anchor has its bits off in the corpus builds, and the 95.6% agreement of group (b) under the tile anchor is evidence for it.
