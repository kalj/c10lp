# #77 whole-corpus A1 screen (benny, 2026-12-30)

Input: own_design.py v3 (checks/77 at 4e77979) on table_seeded15 (the 1ca2d34 v3 table with 15 seeded bits removed: 3 per
tier, 2 interior + 1 rim each), the whole corpus (161,911 builds) in 162 chunks of ~1,000 (shuffled, seed 77), routing-zone
bits, "filtered": true. Kept per chunk: A1 candidates on certified PIPs, A1d destination candidates with a certified PIP in.
Judge: the v3 --judge rule (H >= 12, K >= 6, h >= 0.9 H, k = 0) over all 161,911 builds, raw bits beyond lo_quartus_0000,
computed by judgefast.py (identical to own_design.py --judge on 265 candidates x 2,000 builds: 0 differences).

Candidates: 340,125 unique (A1 32,404; A1d -> certified PIP 308,232; 511 in both).

| set (seeds excluded) | candidates | replicated | share of measured |
|---|---|---|---|
| A1, validated PIPs (false by construction) | 10,913 | 1 | 0.01% |
| A1, not validated | 21,479 | 1 | 0.00% |
| A1d only, validated PIPs | 121,221 | 19,101 | 15.97% |
| A1d only, not validated | 186,497 | 26,667 | 14.58% |

Calibration: validated and not-validated replicate at the same rate in both lists, so neither list carries signal beyond
noise at this rule. A1d's ~15% are destination-mux bits shared by the sources into the destination (s > 0 in every one:
replicated with s = 0 is 0 in A1d).

Replicated A1, seeds excluded (2):
- R24_X5_Y14_N0_I0->R24_X29_Y14_N0_I0, bit (1862,196,4): validated PIP; h/H 19,384/21,385 (0.906), k 0/138,360,
  s 107/2,166; the candidate v3 already found (likely the #80 extra R24 cell).
- C4_X5_Y21_N0_I9->C16_X5_Y23_N0_I0, bit (238,218,0): not validated, "solved for its class" with cells (238,8,1),
  (241,21,1); h/H 407/411, k 0/161,248, s 53/252; in 42 of 162 chunks. The one new lead.

Seed sensitivity: 15/15 seeded bits screened (12 as A1, 3 rim ones as A1d) and 15/15 replicated (h = H in every one,
k = 0); 13 of them have s > 0 (shared with sibling sources), so a rule requiring s = 0 would miss them.

Eligible: of 579,737 certified PIPs in this table, 562,640 are used in >= 3 corpus builds (396,044 in >= 3 builds of
one chunk). (The table count differs from sdecode's 574,330 strict switches; not investigated here.)

Local only (never pushed): chunk outputs, the candidate union and the judged list (bit positions from Quartus builds).
