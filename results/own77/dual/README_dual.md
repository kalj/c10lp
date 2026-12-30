# #77 dual sweep check (benny, 2026-12-30; Kepler, #77 comment 8208701353)

The sweep showed "every code bit set in every use"; a code made of bits that are set anyway would pass at any position.
Dual: per PIP and code bit, **k/K over the corpus builds where the PIP's destination is undriven** (no hop of any routed
path in the build's .route.json ends there): K = such builds, k = those with the bit set. All 161,911 corpus builds, raw
bits beyond the baseline build lo_quartus_0000; code bits set in the baseline are excepted (12 such bits among the
certified PIPs). Codes: master table at 6195d92 (out/strict_switches_goald.json; every swept PIP has a code there or
in the sweep's tables). Runtime 109 s on 24 workers (dual.py; summary by summarize.py).

## Results

| set | PIPs | max k/K = 0 | (0, 0.1%] | (0.1%, 1%] | (1%, 10%] | > 10% | no live bit |
|---|---|---|---|---|---|---|---|
| corpus_swept.json | 93,010 | 92,988 | 22 | 0 | 0 | 0 | 0 |
| certified PIPs used in >= 1 corpus build | 565,005 | 564,939 | 45 | 16 | 3 | 0 | 2 |
| control: identical-design proven PIPs (proven_before303) | 8,308 | 8,304 | 4 | 0 | 0 | 0 | 0 |

- **Swept: 0 PIPs above 1%.** The 22 nonzero ones are edge-column PIPs (X0/X1/X40) with k between 1 and 38 over ~160k
  builds, always on one of the two code bits; 4 proven PIPs show the same pattern (k 1-6), so this is the check's floor
  there (likely builds whose .route.json misses a hop into that destination), not a code made of always-set bits.
- **Certified used, > 1% (3 PIPs)**, all pad inputs at X3_Y0 into C16 wires:
  - IO_DATAIN_X3_Y0_N2_I1->C16_X4_Y1_N0_I2, bit (200,10,7): k/K 3,881/107,365 (3.6%), 48,402 uses
  - IO_DATAIN_X3_Y0_N4_I0->C16_X3_Y1_N0_I5, bit (164,9,7): 2,090/132,236 (1.6%), 27,735 uses
  - IO_DATAIN_X3_Y0_N1_I0->C16_X3_Y1_N0_I1, bit (165,12,7): 1,203/115,620 (1.0%), 30,579 uses
  Not swept PIPs. ycheck.py notes that Quartus's back-annotation leaves out the IO_DATAIN node of X3Y0's pads, so these
  destinations are probably driven in builds whose route record lacks the hop (k counted wrongly as "undriven, set").
  Not verified here.

## Controls
- Seeded codes (4 busy swept PIPs, code moved onto always-set non-baseline bits found on a 2,000-build sample): all 4
  fail, k/K = 1.0.
- Proven PIPs: as in the table (no PIP above 0.1%).
- **C4_X5_Y21_N0_I9->C16_X5_Y23_N0_I0 passes the dual** (Kepler expected a fail): both code bits k/K 0/161,248. Same
  PIP, judgefast (h/H with the PIP; s/S with another source into the destination; k/K undriven):
  - code bit (238,8,1): 411/411; 0/252; 0/161,248
  - code bit (241,21,1): 411/411; 38/252; 0/161,248
  - travelling bit (238,218,0): 407/411; 53/252; 0/161,248
  So the code bits are not "set anyway": (238,8,1) is set in every use and never otherwise; (241,21,1) is shared with
  other sources into the destination (as a mux code's second bit usually is). The dual does not test the travelling
  bit's meaning (an extra bit with this PIP, not part of the code).

## Files
- dual77.json: summary, and the PIPs above 1% (swept: none; certified used: 3) with bits and k/K.
- dual.py, summarize.py: the check. Local only: per-PIP raw counts (dual_raw.json) and the always-set bit sample.
