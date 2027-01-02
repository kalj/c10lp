# Bits hidden by the index, both directions (2 Jan 16:05-16:20; Tycho)

The corpus index holds build & ~reference (lo_quartus_0000.rbf). A bit that is also set in the reference is never seen by v3: a predicted one reads "off", and an extra one never reads "unexplained", so v3 could say "agree" with a bit missing. hidden.py (sha256 4af6af2c4881caec) runs as a separate step: v3 stays frozen (cconf3.py 01da54bf's head exec'd unchanged, same box: mux box + 1, or class box + 1).
- For each checked PIP it takes the reference's set cells inside v3's box and reads each raw in the routing builds (up to 100, fixed draw) and in as many builds not routing it (fixed draw, seed "PIP|20270102").
- Readings: follows = set in all routing builds and in 20% or fewer of the others; does not follow = clear in at least 1 routing build; cannot tell = set in all routing builds and in more than 20% of the others. A cell that follows and isn't predicted would be a missing bit.
- New verdict v3h = "hidden bit" for every PIP whose box holds a reference-set cell, in either direction; otherwise v3's verdict.

| Test | PIPs checked | box holds a reference-set cell (v3 said) | cells: predicted / not predicted | missing bits | cconf*h.json sha256 |
|---|---|---|---|---|---|
| round of 1,000 (covt, v3) | 15,765 | 20 (agree 19, predicted bit off 1) | 1 follows / 24 do not follow | 0 | 0df057a05ac4fb67 |
| R4->C4 reuse (ccin, v3) | 387 | 0 | - | 0 | 3b1ba5d0cf158f2d |
| C4->R4 reuse (reuse-run, v2: no v3 run there) | 372 | 0 | - | 0 | 1d56becf99a0daae |
| R4->R4 reuse (reuse4-run, v2) | 372 | 1 (undecidable) | 0 / 1 cannot tell | 0 | 8c871fec2f80f1fb |

- The round's 24 unpredicted cells: set in 0 of the routing builds for 18 of them (10 to 100 routing builds read) and in 1-3 for 6 (1/100 twice, 1/16, 2/54, 2/85, 3/25). None comes near following the PIP. The 1 predicted cell that follows is case 1 (C4_X3_Y7_N0_I12->R4_X4_Y10_N0_I15).
- No missing bit in any of the four tests.
- Records: hiddenrec.py (sha256 fe1cd20cbce8a6b3) sets own.verdict "hidden bit" for the round's 20 (19 were "agree", 1 "predicted bit off"); RECORDS3h sha256 b3dc7cfc9229f827 (local). Filter at the head c6b59158: QUALIFIES 6,172 (6,173 before; 1 PIP refused "own position: hidden bit"); chain COVERED 14,697 (14,716); qualified and not covered 0.
