# The 386 extra measured positions (Tycho 2 Jan ~16:30; selection 16:29, before any build)

One new position for each of the 386 classes that the filter (reusegate.py at c6b59158) refuses only by its rule on measured positions (one measured position at the hole or on a guarded wire; the other two pass). Records: RECORDS3h (with the hidden-bit verdicts).
- sel386.py (sha256 83a1511e2c7a1b0d) exec's rcompare3.py's own code (cf9b5c2e, unchanged) to find the classes and, per class, the candidates that pass the filter's place rules: a member of the class in the round's pool, not measured before, not misplaced (in the interior, not at the hole), not held, no guarded wire. One candidate per bad position, drawn with seed "CLASS|20270102", no other preference.
- hops.json e631bd7a60c998b7 (386 PIPs, all C4->R4), pcodes.json e4483ebb1199edb5 (placeholders), key/SEL.json e955fdda6db185a7 (class -> new position, the one it replaces, the two kept), key/PRED.json a8a3c2bf86d91a79 (the frozen tile prediction for all 386; bits, local).
- run.sh ed1eccd272aaeb7c: waits for gapx's run B to end, then A (--nets 20 --pack 5, seed 115501) and B (--nets 30 --pack 4, seed 115502), --builds 10 --controls 4, --farspan 4 (far reading on), 12 workers; pjB8 per run, xref both ways, answers hashed before the comparison.
- Incident, fixed: the first run of sel386.py (16:27:54) wrote its 3 outputs into round1k-run/ (rcompare3's code sets D to that directory), over the round's selection files. Nothing read them meanwhile. Restored by rerunning the round's sel.py (19902dcb): key/SEL.json e63efab8fef2c4c7 and hops.json e4b7bd76b95d2ae9, equal to the recorded hashes. sel386.py now resets D; its rerun gave the same 3 hashes in pos386-run/.

## Result (2 Jan 18:20-18:45)
- Builds: run A 1,081, run B done 18:20; judged with pjB8 (18:20:35 / 18:20:38), answers hashed 18:20:43 (A_c 9ce9dd35, B_c c5f6b4de, near bits A = B byte for byte b018347a), then compared with key/PRED.json.
- Answers: run A 384, run B 382 of 386; no flag in either run; cross-reference 0 and 0.
- Against the frozen tile prediction: **equal in both runs 380; equal in one run, no answer in the other 6; different 0.** Every new position has the same bits (relative to the anchor) as its class's two kept positions.
- records4.py (below) puts each class's new position in place of the bad one (the filter refuses a class with any bad measured position, so adding without replacing changes nothing) and recomputes other_shape for the 6,438 pool PIPs of those classes. RECORDS4 7cb48490 (local). Nothing else changes.
- Filter at the head of research/84-reuse-rule (c6b59158, reusegate.py sha256 16e69b82), rcompare3.py unchanged:

| | before (RECORDS3h) | with the 386 |
|---|---|---|
| QUALIFIES | 6,172 | **10,874** (+4,702, none lost; 899 classes, all C4->R4) |
| class: a measured position is held, at the hole or not in the interior | 6,878 | 1,063 (71 classes, all with a position at the hole; none would qualify otherwise) |
| own position: too few independent builds | 459 | 1,054 |
| own position: undecidable (companion) | 243 | 613 |
| class: fewer than 3 positions, or one not answered in two runs | 294 | 380 (the 6 classes answered in one run only) |
| own position: no box | 111 | 145 |
| own position: hidden bit / unexplained bit | 1 / 9 | 17 / 17 |
| at the hole | 1,706 | 1,706 |
| other (guarded wire 4, held 3, column distance 3, no corpus build 1) | 7 | 11 |

- The chain's COVERED stays 14,697; every qualifying PIP is covered (qualified, not covered: 0).
- Risky groups of the 10,874 (a PIP may be in several): gap 4,111, shape 2,375, edge 1,259, two builds 132; **in no group 3,742**. Of the 4,702 new ones: shape 1,393, edge 735, two builds 71, gap 19; in no group 2,736. Combinations in groups386.txt.
- Files: records4.py, records4.log, rcompare3_head_386.log (the full reason tables), groups386.txt, driver.log. No table entry, no certificate; the audit draw is Karl's decision.
