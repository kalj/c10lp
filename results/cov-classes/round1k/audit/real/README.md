# The #84 audit: draw and rules (written 2 Jan 18:52, before the first build)

GO from Tycho at 18:48 (Karl approved the rule at 36d422f, this audit, and the release if nothing is wrong, per Tycho; Kepler agreed on #84, comment 8312765237).

## Draw (once, 18:49:41)
- audit_draw.py (8a44cfa0, the version Tycho read at f1abb79). Records RECORDS5 78c94d1c, reusegate 36d422f (ec8890f0), margin 0.05, seed "8312765237". One run, no second draw.
- Pool 8,651 PIPs in 896 classes (all C4->R4). Counted checks needed 2,596; target 2,733.
- **Drawn 2,772**: the 2,733 plus 39 to bring "two builds" to 64. Classes reached 853 (448 needed).
- Groups drawn / pool: shape 777 / 2,375, edge 266 / 793, two builds 64 / 99, gap 1,013 / 3,240.
- draw.json bc2e99bb2faba222; draw_about.json (counts and hashes).
- Kepler's line: the "gap" group here is one kind only (the row wire three columns left of the column wire, dx = -3), so its result says nothing about other kinds with mixed distances.

## Prediction (before the first build)
- key/PRED.json, local: the class prediction per drawn PIP, i.e. the round's tile prediction (round1k-run/covt/key/PRED.json, the class's answers at the PIP's own tile anchor), copied unchanged. **sha256 96b233cb3a8c668e.**
- setup.py: hops.json f22593e914b517b9 (the draw shuffled with "8312765237|hops"), chunks c1-c4 of 693 (362e5adc, df1cd0bc, d59ad1eb, e72b535a), placeholder pcodes.

## Settings (as the round)
- run.sh 9e4daaff = round1k-run/run.sh with only paths, names, chunk count and seeds changed.
- Per chunk two runs side by side: A --nets 20 --pack 5, B --nets 30 --pack 4; --builds 10 --controls 4; --farspan 4 (far reading on); 12 workers; VARY=1.
- Master 1895d23 worktree; judge pjB8 (a2776f3b, CRC bytes dropped); xref both ways.
- Answers are hashed per chunk before any comparison with key/PRED.json.

## How outcomes count (Tycho 18:48)
- **equal**: both runs answer and both equal the prediction.
- **more**: either run has a bit too many. **missing**: a bit missing. **other**: anything else different, or the two runs disagree.
- An open far flag or extra bit in either run counts as **more** until it is explained by name. CRC bits, and bits of a companion PIP that can be named, count as explained, as in the round; each case is listed.
- **unanswered**: only one run answers, or none, even if the one answer is equal. No re-probing to fill gaps, no replacements.
- One more / missing / other stops the kind; Tycho is told at once, and the runs still finish.
- Then reusegate.release() (36d422f) judges the audit: AUDIT = {pip: {"how": "probe", "outcome": ...}}, with the draw.

## The comparison (compare84.py 3b89c3b0, written 19:35, before any answer is read)
- It applies the rules above per judged chunk and writes AUDIT_local.json (outcomes only, no bits; the input of reusegate.release()) and compare84.json (counts, and the names of any PIP that isn't equal or unanswered).
- Tycho 19:3x: no chunk is compared with the prediction until Kepler answers the question on too many unanswered PIPs, or until 21:30 (then the old wording stands: too few checks means no release). Judging and hashing per chunk go on.

## compare84.py v2 (5886c37d, 19:32, before any answer is read; replaces v1 3b89c3b0)
- Why (Tycho): v1 made every PIP that only one run answers "unanswered", also when that answer differs from the prediction, so a wrong answer could disappear. A difference in one run is enough.
- v2, in this order:
  1. An open flag in either run (not refuted by that run's xref; a missing xref entry counts as open) is "more", listed for explanation by name.
  2. Any run with bits to read (an answer, or a refuted flag) whose near bits differ from the prediction is "more" if a run has a bit too many, else "missing". It doesn't matter whether the other run answered. ("other" can't occur with bit sets; it stays for completeness.)
  3. Both runs readable and equal to the prediction is "equal". Refuted-flag runs counted this way are listed by name.
  4. Otherwise "unanswered".
- Errors, not defaults: a drawn PIP absent from a run's judged file or from PRED, an unknown status, or a readable run without near bits. With all four chunks it asserts that the audit holds exactly the draw.
- `compare84.py --test` (made-up inputs):
  - a one-run equal answer is unanswered;
  - a one-run answer with a bit more, or with a bit missing, stops;
  - a refuted flag with equal bits is equal; with other bits it stops;
  - an open flag is more;
  - a lost status or a PIP absent from a run is an error.
  All pass.

## The order, committed before chunk 1 is judged (19:33; Kepler on #84, comments 8313768356 / 8313785809)
- order/order_full.json: the full shuffled order of the 8,651 that audit_draw.py used, random.Random("8312765237|C4>R4") over the sorted pool. sha256 81a5afc98044d2d9b0cf5cc8869a10646b6e94b8b0d169abd9d3e05d330e1dfe. Rebuilt and checked: its greedy first part (2,733 under the cap) lies inside draw.json, and the draw is those plus the 39-PIP group top-up.
- order/next600.json: the next 600 PIPs in that order that aren't drawn yet, under the cap of 10 per class counted together with the draw. sha256 bb1563ac524e591234439818f5bbb7bb2f3de0d51ba0cca2ea297e576c9b67a7. 443 classes; edge 42, gap 220, shape 162.
- **NOT to be built.** A continuation changes a rule Karl approved; Karl decides. This only makes it possible and checkable.

## compare84.py v3 (66d119b5) and nocause.py (95e64fbd), 19:36, before any answer is read (Kepler on #84 point 2; Tycho point 3)
- Causes of "no answer", from pjB8's code (a2776f3b, lines 33 and 36):
  - **in no build** (H = 0);
  - **no control build** (C = 0 with H > 0; the judge doesn't search then);
  - **too few honoured builds or controls** (H < 8 or C < 4, searched, no far bit);
  - "other" for anything else (none is possible in that code).
  - An empty search with H >= 8, C >= 4 is an "answer" with no near bits, which already counts as "missing".
- nocause.py, per chunk and run, for every PIP with no answer:
  - the cause, with the judge's own H and C (it uses the judge's loader and stops if H differs);
  - a raw reading of every build of that run that routes the PIP: in how many is a PREDICTED bit clear;
  - "judge found no bits": searched, near = far = 0, H >= 2.
  - Writes judged/nocause_cNr.json (counts, no bits).
- classify() v3, after v2's steps 1-2:
  - a no-answer run with a predicted bit clear in any of its routing builds is "missing" and stops the kind;
  - a no-answer run where the judge found no bits with H >= 2 is "other", wrong until explained by name;
  - only the rest is "unanswered", reported by cause per run and by risky group.
  - A no-answer run without a nocause entry is an error. A chunk with only one run judged is an error.
  - The final AUDIT_local.json comes from one run over all four chunks; its hash goes in the record.
- Tests:
  - compare84 --test, made-up inputs, all cases including the new ones, pass.
  - nocause.py on the ROUND's old chunk c1A (not audit data): its 11 no-answer PIPs found, all "too few honoured builds or controls", H equal to the judge's, 0 with a predicted bit clear.
  - The same with the made-up prediction shifted by one frame: 11 of 11 caught as clear. The test files were deleted.

## v4: compare84.py (b79c9f39) and nocause.py (c86628f7), 19:50, before any answer is compared (Kepler on #84, comment 8313895304)
- Why, per point:
  1. "The judge found no bits" is listed, not a stop. If every predicted bit is set in every build that routes the PIP, there is no evidence against the prediction: the judge finds nothing because a control has the bit too, or there are too few builds. Such a run is "unanswered", listed with name, run, H and C. A run without an answer still stops the kind when a predicted bit is clear in a routing build.
  2. An empty prediction is an error in both scripts. **Drawn PIPs with an empty prediction: 0 of 2,772** (1,640 have 2 bits, 1,132 have 1).
  3. nocause's cause "other" is an error (pjB8's code has no such case).
  4. The audit holding exactly the draw is an explicit error (check_draw), not an assert. A chunk named twice is refused.
- Tests:
  - compare84 --test adds all four points, and checks that a clear predicted bit still stops a "no bits" run. All pass.
  - nocause v4 on the round's old chunk c1A gives the same result as v3. With a made-up empty prediction for one PIP it stops with "an empty prediction". The test files were deleted.
- Also here, unchanged: extra84.py (ad400891, Tycho: a list, not counted, of no-answer runs where the judge saw near bits beyond the prediction) and chunkcmp.sh (runs nocause A/B, compare84 and extra84 after each chunk's "judged and hashed" line).
- chunkcmp.sh was stopped at 19:49 (no comparison had run) and restarted after this push. These versions are fixed for the whole audit.
- Note (Tycho, on reading v4): compare84 --test's "named twice" case calls main(), which reads the local key/PRED.json first. So --test only runs to the end on benny, where that file is. No change made; the scripts stay fixed.
