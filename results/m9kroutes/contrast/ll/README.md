# m9k-contrast (#106): full local-line run (benny, 31 Dec 00:42–00:47) and step-4 controls

After the pilot gate (LL PASS), all 102 remaining local-line destinations with a 3+ cell step-1 code were run.
- **Builds:** 1,261 forced builds (LL: another source into d, 1,153; H: the same hop in another layout, 108) on 775 bases.
  - 308 s at W=22.
  - 0 Quartus fit/asm failures.
  - 45 plan errors (the segment to replace crossed an RCF branch point); not built.
- **Forcings honoured:** 1,144/1,261 (91%).

**Rule** (`analyse.py`, v3), starting from each hop's step-1 code:
- AND over the forced builds where the hop is present in the back-annotation;
- minus OR over builds where u is driven and d is undriven;
- builds where d is driven by another source: a cell goes only if it is set in ≥ 90% of ≥ 5 such builds over ≥ 3 sources (H3).

**Result: 75/102 regular (1–2 cells), 27 still at 3+ cells, 0 empty.**

| Evidence that made a code regular | Hops |
|---|---|
| clear in a forced use of the hop (B/H) | 33 |
| clear in a forced use and an H3 layout/port cell | 2 |
| H3 layout/port cell, with forced uses present | 10 |
| H3 layout/port cell only (no forced use of the hop honoured): **marked weaker** (`evidence` field, Tycho 31 Dec) | 30 |

- The 27 not regular: 17 have no honoured forced use of the hop at all. All 27 have 1–5 other-source builds, mostly too few for H3. More builds would be needed; this method doesn't separate them now.

**Controls** (`controls.py`, `controls.json`, pilot + LL together):

| Control | Result |
|---|---|
| A. Fake hop: AND over same-site forced builds with d undriven must be empty | **117/117** |
| B. The new code differs from every other source's code into the same d | **103/103** |
| S. 10 seeded foreign cells, set in all the hop's forced uses, must be removed (8 set where u drives another net, 2 layout/port-like) | **10/10** |

v2 of the rule failed B at 86/89: 3 new codes equalled another source's code into the same d, because v2 also subtracted builds where both u and d were driven. Fixed in v3; the v2 numbers are not used.
