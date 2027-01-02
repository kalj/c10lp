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
