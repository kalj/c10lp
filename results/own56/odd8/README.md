# #56 odd8: the 11 odd switches plus 2 without a result, probed again with more controls (1 Jan 2027)

## Setup
- Worktree c10lp-own56, the research/56 entry (C10LP_ENTRY56=1), the routed-file planner. All the same as the full run.
- Command: `tiersample.py --farspan 4 --builds 10 --controls 8 --pack 5 --workers 8 --seed 109101`, with the #60 control.
- 47 builds, 20:52-20:58.

## Result: all 12 probed switches confirmed, 0 contradicted, 0 possible extra cell

| Switch | #56 verdict | odd8 verdict | far side | honoured | usable controls |
|---|---|---|---|---|---|
| R4_X30_Y19_N0_I1->C4_X31_Y15_N0_I13 | far side not measured | confirmed | refuted | 9 | 8 |
| R4_X39_Y9_N0_I6->C4_X39_Y5_N0_I16 | far side not measured | confirmed | refuted | 8 | 7 |
| R4_X25_Y28_N0_I25->C4_X27_Y24_N0_I18 | far side not measured | confirmed | refuted | 10 | 6 |
| R4_X15_Y22_N0_I25->C4_X16_Y23_N0_I6 | far side undecided | confirmed | refuted | 10 | 8 |
| R4_X22_Y13_N0_I28->C4_X23_Y9_N0_I20 | far side undecided | confirmed | refuted | 10 | 8 |
| R4_X35_Y28_N0_I6->C4_X37_Y24_N0_I16 | far side undecided | confirmed | u's, not the hop's (set in every control) | 10 | 8 |
| R4_X25_Y16_N0_I28->C4_X25_Y12_N0_I20 | far side undecided | confirmed | refuted | 10 | 8 |
| R4_X25_Y16_N0_I28->C4_X27_Y12_N0_I20 | far side undecided | confirmed | refuted | 10 | 7 |
| R4_X10_Y21_N0_I28->C4_X11_Y17_N0_I20 | far side undecided | confirmed | refuted | 9 | 7 |
| R4_X2_Y2_N0_I14->C4_X3_Y3_N0_I10 | far side undecided | confirmed | refuted | 10 | 7 |
| R4_X16_Y3_N0_I17->C4_X15_Y4_N0_I0 | far side undecided | confirmed | refuted | 10 | 8 |
| R4_X31_Y28_N0_I28->C4_X32_Y24_N0_I20 | 0 honoured (pilot) | confirmed | refuted | 10 | 8 |

- **R4_X27_Y7_N0_I7->C4_X28_Y3_N0_I17** has no model code, so there is nothing to test. It is not in the records.
- **The #60 control** gave its expected verdict: "code cell not set", with a far cell that the code lacks.
- **R4_X30_Y19_N0_I1->C4_X31_Y15_N0_I13** is already certified on master by another entry. It is confirmed here, with its far cells refuted on 8 usable controls.
- **R4_X15_Y22_N0_I25->C4_X16_Y23_N0_I6** is the switch that pack test 1 turned from undecided into confirmed on 3 controls. At 10/8 it is confirmed with its far cells refuted, so pack test 1's verdict was right in the end. It still counts against 3 controls, because those 3 controls read the far cell as u's, while 8 controls show the far cells have nothing to do with the hop.
