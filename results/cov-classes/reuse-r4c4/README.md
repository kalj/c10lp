# R4->C4 reuse test (Tycho 2 Jan ~06:05, after Kepler on #84): selection fixed and hashed before any build

Runs after the round of 1,000 and its audit, before the 503 undecided inputs. Same method as the C4->R4 and R4->R4 reuse tests: per class key 2 learning + 3 test positions, the prediction is made from the learning positions and hashed after the answers, then compared.

## Selection (sel.py 41158e8645d33bf0, seed 20270111; key/SEL.json a9d6b7975d3a9ed4, never read by the run; hops.json eecf3b9292c68f70)
- Pool: missing R4->C4 PIPs: in #56's routed file, not certified on master 1895d23, no model feature bits, not used before (pilot, hidden2, speed batches, #56's entry: e56.json e728a6db5bac1249); both wires x 3-36, y 2-27. Eligible keys: at least 6 such members and no certified member: 3,502.
- Groups (first that fits): r3-288 wrong / hole / block / clean.
  - **r3-288 wrong (9 keys)**: the keys of r3-288's 58 wrong-or-doubtful R4->C4 PIPs. All 58 have model bits (r3-288 probed the model's codes), so for this group the "no model bits", "no certified member" and "not used before" rules are dropped: members are the key's routed, uncertified inside PIPs, at least 5. 49 of the 58 fall in 9 such keys. One wrong PIP of each is forced into the test positions. (v1 of sel.py, kept as sel_v1_norwrong.py, had 0 keys here; replaced before any build.)
  - **hole (25 of 130 eligible)**: a member with an end in or next to the hole (X1-10, Y14-20).
  - **block (66 of 2,400)**: a member whose column interval [min x - 1, max x + 1] holds X13, X18, X25 or X34.
  - **clean (30 of 972)**: the rest.
- 130 keys, 650 PIPs. Positions: farthest points on v's position; learning = the first two.
- The probe gets placeholder codes, never a model code.

## Runs (planned)
As the reuse tests: A (--nets 20 --pack 5), B (--nets 30 --pack 4), --builds 10 --controls 4 (the round's setting), 12 workers, judge pjB8.py (a2776f3b), xref both ways, answers hashed before the prediction is made.

## Scripts fixed before the first build (2 Jan 12:46; the "~13:05" in the predict.py and compare.py headers is a slip, they were written at ~12:45)
- **Anchor (Tycho 2 Jan ~12:45, after the round's C4->R4 anchor flaw).** An R4->C4 PIP is anchored at the tile tile_pips gives it: the corner turn sits in the C4's driver LAB at the R4's row, i.e. tile (C4's X, R4's Y). The model bits of the 76,940 certified R4->C4 PIPs agree: all lie in the C4's column, and at a fixed row offset from the R4's row, whatever the C4's row. 68,098 are in a LAB column; 8,842 have the C4 in a block column, where they lie in the frames after the LAB column before it, as vanchor treats such columns.
- On this selection the tile anchor and v's anchor differ by the same offset at all 5 positions of every key: 0 of the 390 test PIPs differ from their learning positions. So the earlier anchor would give the same result; predict.py uses the tile anchor anyway.
- Hashes (sha256, first 16): run.sh 512d56f1c08654ad, predict.py c259384d994dfa77 (reuse4-run/predict.py with the tile anchor and this selection's four groups), compare.py 6e199bb154f83b06 (reuse-run/compare.py with the four groups and the forced-wrong test PIP apart), pjB8.py a2776f3bee967a9d, memwatch.sh 5f2e15fb158d7a02 (16 GB per run), hops.json eecf3b9292c68f70, pcodes.json 18a978b716b03397, key/SEL.json a9d6b7975d3a9ed4.
- Runs: A --nets 20 --pack 5 seed 115201, B --nets 30 --pack 4 seed 115202, --builds 10 --controls 4, 12 workers. Each run starts only when at least 22 GB is free (the round's corpus checks hold about 36 GB), so B may start later than A.
- C4->R4 reuse (reuse-c4r4, 358 of 358) used v's anchor too. There the offset between v's anchor and the tile was the same at all 5 positions in all 130 keys (0 of 390 test PIPs differ), so its column gaps were equal and the old anchor gave the same result.

## Results (2 Jan 2027, 15:04-15:08)
Run A: 1,820 builds in 3,634 s, peak RSS 8.3 GB. Run B (started 13:47 at the memory gate): 2,275 builds in 4,562 s, peak 8.9 GB. Judge pjB8.py: A 635 answer / 14 no answer / 1 flagged, B 641 answer / 9 no answer. Answers hashed 15:04:23 (logs/answers_hashed.txt); prediction from the learning positions made and hashed after (predict.py c259384d, key/PRED.json sha256 d0b0a29573eb29e9, 15:07:40), then compared (compare.py 6e199bb1).
- Predictions: 129 of 130 keys. 1 hole key had no prediction because a learning position was unanswered in both runs. 0 keys' learning positions disagreed.
  - 387 test PIPs with a prediction: 330 with 1 bit, 57 with 2.
- **Main number: 385 of 385 answered test PIPs equal the prediction.** 0 missing a bit, 0 with more, 0 other.
  - 377 of them were answered in both runs, all equal; 8 in one run only (1 of these flagged in the other run).
  - 2 test PIPs were answered in neither run; 3 have no prediction (the hole key above).
  - Split:
    - r3-288 wrong 27 / 27, including 9 / 9 of the forced-wrong test PIPs (the PIPs r3-288 found wrong or doubtful: the prediction from the class's learning positions equals the measurement, not r3-288's model bits)
    - hole 72 / 72
    - block 197 / 197
    - clean 89 / 89
    - C4 wire not in a block column 313 / 313 (305 in both runs); in X13/18/25/34 72 / 72 (72 in both)
- Run agreement: 629 of 629 PIPs answered in both runs give the same bits (all 650 PIPs, learning and test).
- Differences to explain: none.
- Bound: per key, 0 of 129 keys with an error, below about 2.3% of keys at 95% (rule of three). Per PIP, 0 of 385 would give below about 0.8% only if the PIPs were independent.
- Corpus check of the predictions (cconf2 1c59c868 and cconf3 01da54bf, as the round): queued at 15:08 behind a 24 GB memory gate, results to follow here.
