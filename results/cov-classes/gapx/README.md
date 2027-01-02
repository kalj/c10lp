# Blind test of reuse across column distances, all three kinds (Tycho 2 Jan ~15:35; Kepler #84 comment 8308919163, question 3)

Why: in the three reuse tests the distance between the two wires' columns was the same at every position of a class, and that is where the C4->R4 anchor went wrong. This is a test of the method. It replaces the earlier blind draw of 100 from group (b), and gives no table entry or certificate. Rule (Tycho): for C4->R4, one wrong case that survives a look stops the reuse of group (b); group (a) has its own check.

## Fixed before the first build (2 Jan, pushed before run A starts)
- Distance (gap, whole frames) of u->v: frame of vanchor(u's X, R) minus frame of vanchor(v's X, R), R = the R4 wire's row. For C4->R4 this is gapsplit.py's gap.
- Anchor = the tile the PIP lives in (nextpnr/c10lp_arch_gen.py tile_pips):
  - C4->R4: tile (C4's X, R4's Y), as analyse_tile.py 080f7355.
  - R4->C4: tile (C4's X, R4's Y), as the R4->C4 reuse test.
  - R4->R4: tile (r4r4model.drive_lab(u's X, v's X), the row): v's start column for right-going wires, 3 columns back for left-going ones.
- Common rules: both ends in the interior and not at the hole, and not held, cut, refused or on a guarded wire, all as mapping/reusegate.py at 57c227d decides them; never probed before (pilot, hidden2, speed batches, #56's entry, the three reuse tests, the round of 1,000); in #56's routed file; one class once per kind.
- Selection (sel.py):
  - C4->R4: 100 PIPs of the round's measured classes whose gap isn't the gap of all of their class's learning positions (group (b)), one per class, 100 classes drawn from the 345 that have one after the rules. Prediction: the frozen tile version's, copied now (key/PRED_c4r4.json). Sort: 88 have a gap that 2 of the 3 learning positions have, 12 one that 1 of 3 has.
  - R4->R4 and R4->C4: class keys (CS.key_of) of missing PIPs (not certified on 1895d23, no model bits). Eligible: two gaps with at least 2 members each. Per class 3 learning positions (2 at the first gap, 1 at the second) and 2 test positions: one at the second gap (learnt by one), one at a gap no learning position has (learnt by none) where the class has one, otherwise another at the second gap (learnt by one, second; counted apart).
  - The pool gives few classes with a third gap: R4->R4 8,079 classes, of which 210 are eligible and 3 have a third gap; R4->C4 14,688 classes, of which 169 are eligible and 0 have a third gap. So: R4->R4 40 classes, test PIPs 40 learnt by one + 3 learnt by none + 37 learnt by one (second); R4->C4 40 classes, 40 learnt by one + 40 learnt by one (second). In most classes the class key fixes the gap.
  - 500 PIPs in all: C4->R4 100 test; R4->R4 120 learning + 80 test; R4->C4 120 learning + 80 test.
- Prediction (predict.py, after the answers are hashed): R4->R4 / R4->C4 from the learning positions alone, relative to the anchor above. A class gets a prediction if its learning position at the second gap and at least one at the first are answered, and all learning answers (every run, every position) are equal. Otherwise no prediction, and "learning positions disagree" is listed per class as a finding.
- Compare (compare.py): equal / missing a bit / has more / other / unanswered / no prediction, per kind and per sort of distance, with "in both runs" beside; a wrong one reported as it is.
- Runs (run.sh): one at a time. A --nets 20 --pack 5 seed 115301, B --nets 30 --pack 4 seed 115302, --builds 10 --controls 4, 12 workers, judge pjB8.py, xref both ways. A starts at >= 14 GB free, B at >= 22 GB; each is stopped at twice its expected time (A 6,000 s, B 7,200 s). memwatch.sh stops a run above 16 GB.
- Hashes (sha256, first 16): sel.py 6da947ce0fdc818e, predict.py 915848b629edea37, compare.py 9515198d8bd37e57, run.sh c2505a2d9e8e4b5a, memwatch.sh 202815f4028bd293, pjB8.py a2776f3bee967a9d, hops.json b3c11ae3d333cad2, pcodes.json 2304515c6c5ff8d6, key/SEL.json 5ff669e8e6398bd1 (never read by the runs), key/PRED_c4r4.json c4a177cec967b71e (local: bits).
- Header time fix before the first build (15:35): the three scripts' headers said "~15:40" / "~15:45"; they were written 15:30-15:34. Only the comment lines changed; the hashes above are the fixed files' (before: sel.py 282a4290, predict.py 3f6f508a, compare.py e568dff8). The selection outputs are unchanged.

## Results (builds 15:34-17:11, judged 17:11:21, prediction 17:13:35, compared 17:14)
- Run A: 1,400 builds, 2,396 s, 6.9 GB; answer 492, no answer 8. Run B: 1,750 builds, 2,868 s, 7.4 GB; answer 493, no answer 7. Far bits: 0 in both. Answers hashed before the key was read (answers_hashed.txt). The driver was paused with SIGSTOP 15:48-16:23 between its runs, so the round's probe of 4 could run first (Tycho); run A continued meanwhile.
- The two runs' answer files (A_local / B_local) are identical: the same near bits for every one of the 500 PIPs, from builds that differ (the H / C counts differ for 475 of 500).
- key/PRED.json 1c2a33e3918f820e (predict.py, hashed before compare.py ran): C4->R4 100 (the frozen tile prediction), R4->C4 40 classes predicted, R4->R4 24 classes predicted and 16 with "learning positions disagree" (no prediction, listed in disagree.txt).

| Kind | Test group | equal | no prediction | wrong | equal in both runs |
|---|---|---|---|---|---|
| C4->R4 | learnt by 2 of 3 | 88 | 0 | 0 | 86 |
| C4->R4 | learnt by 1 of 3 | 12 | 0 | 0 | 12 |
| R4->C4 | learnt by one | 40 | 0 | 0 | 40 |
| R4->C4 | learnt by one (second) | 40 | 0 | 0 | 38 |
| R4->R4 | learnt by one | 24 | 16 | 0 | 24 |
| R4->R4 | learnt by one (second) | 24 | 13 | 0 | 24 |
| R4->R4 | learnt by none | 0 | 3 | 0 | - |

Test PIPs answered in both runs: 255, runs agree 255. No test PIP got a wrong prediction.
- C4->R4 (the blind test of the round's group (b)): 100 of 100 equal, 12 of them at a column distance only one learning position had. The tile anchor holds at distances the class was barely or not directly learnt at.
- R4->C4: 80 of 80 equal; the anchor vanchor(C4 x, R4 y) holds across distances.
- R4->R4 (anchor drive_lab: v's column for right-going wires, v's column + 3 for left-going ones): the 16 classes whose learning positions disagree are all left-going (shift +3 / +4) with learning positions at column distances 105 and 363 (or 130 and 398). The large distance presumably means a block column between the two wires' columns at that position (inferred from the frame count, not checked against the floorplan here). By class:

| R4->R4 classes | learning gaps | agree | disagree |
|---|---|---|---|
| left-going, small distances only | 95/105, 130/140 | 13 | 0 |
| left-going, large distance (block column, inferred) at one position | 105/363, 130/398 | 2 | 16 |
| right-going, large distance (block column, inferred) at one position | -367/-105, -402/-144 | 9 | 0 |

  So for left-going R4->R4 PIPs the anchor v's column + 3 doesn't carry across a block column (where the bits go there isn't settled by this test). The 24 agreeing classes' 48 test PIPs are all equal. R4->R4 reuse across a block column needs its own rule or measurement; nothing here is certified.
- Not a table entry, not a certificate.
