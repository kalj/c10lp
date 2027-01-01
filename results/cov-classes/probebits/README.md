# probebits: can a probe measure a PIP's feature bits from its raw builds? (1 Jan 2027, records only)

Test set: 500 of #56's confirmed PIPs (random, seed 56500). Their model feature bits are the truth, hidden from the search. Builds: #56's 15 chunks (raw .rbf, so nothing is hidden). Script: probebits-run/pb.py. Counts and names only.

## Method
- **Builds:** H = the chunk's builds that route u->v (honoured). C = builds that route u to another target and don't route v at all (usable controls).
- **Found** = bits set in every H build and in no C build, and unknown in at least one H build. A bit is unknown when no other routed PIP's feature bits in that build hold it; the PIP's own bits are never used to explain. No background rule.
- **Near box** (chosen without the truth): LAB anchors of every column and row the two wires' names span, ±4 LABs, then classsolve's -30..+34 frames and -170..+10 rows. Bits outside it are "far" and counted apart.
  - A fixed window around v's name point missed the true bits in 14 of 20, because a wire's multiplexer isn't at its named point.
- **Classes:** exact / plus more / part / part plus others / others / nothing.

## Result (500 PIPs)
| Honoured / controls | exact | plus more |
|---|---|---|
| all builds (typically 10 honoured, 3-24 controls) | 500 | 0 |
| first 6 honoured, first 4 controls | 485 | 15 |

- **Swap control** (200 PIPs, honoured and controls swapped at random, each swap moving at least one build across): nothing found for 200/200.
  - Chance allows a hit only when a swap leaves the split unchanged: 1 in C(H+C, C), e.g. 1 in 1,001 for 10+4.
  - The first run's one "exact" came from a non-reproducible seed (Python's per-process hash). 50 fresh swaps of that PIP found nothing. Fixed (crc32 seed, at least one build moved) and rerun.
- **By wire kinds:** R4->C4 297, C4->R4 82, LE_BUFFER->R4 49, C4->C4 47, R4->R4 15, LE_BUFFER->C4 10; all exact.
- **By v's next PIPs:**
  - 1 next PIP: 6. 2: 29. 3 or more: 465.
  - The next PIPs have feature bits: all of them 476, some 22, none 2.
- **Far bits found** (outside the box, not judged): 0 for 362 PIPs, 1-2 for 102, 3 or more for 36.

## #56's 11 non-confirmed (near reading agreed; far side undecided 8, not measured 3)
- All builds: 11/11 exact. 6/4: 10 exact, 1 plus more.
- R4_X39_Y9_N0_I6->C4_X39_Y5_N0_I16 has only 1 usable control and then reports 149 far bits. One control is useless for far bits.

## The 15 "plus more" at 6/4, on the same builds
| Honoured / controls | 6/3 | 6/4 | 6/5 | 6/6 | 6/8 | 8/4 | 10/2 | 10/3 | 10/4 | all |
|---|---|---|---|---|---|---|---|---|---|---|
| exact of 15 | 0 | 0 | 5 | 9 | 10* | 9 | 9 | 10 | 11 | 15 |

\* 8 of the 15 have fewer than 8 controls. Both more honoured builds and more controls help. Setting for the next pilot: 10 honoured, at least 5 usable controls; below that, "no answer".

## Not done
- r3-288's wrong PIPs: its worktree and builds were retired after its push. Only its records remain, so they are in the pilot instead.

## Reservation (Tycho)
These are #56's confirmed PIPs, whose wires are well understood. Around a PIP without known feature bits, the driver and the next PIP often lack bits too. That is what the pilot (probebits-pilot) tests.
