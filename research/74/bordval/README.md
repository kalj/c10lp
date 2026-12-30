# Border predictions: sweep + dual (benny, 2026-12-30)

The coordinator asked for this as the release gate's evidence for #74's border predictions (DECISIONS: corpus sweep and
dual). **Nothing goes into the table**: that is a refinement decision for Karl.

**Group.** Border switches from `../borders` (our C4 Y0 home-row table; C4 Y1 I48-59; R4 X0) whose predicted code held
in the screen, not certified, destination column not X12 / X29 (spine): **16,695**. By rule: C4 Y0 11,661,
C4 Y1 I48-59 4,108, R4 X0 926 (`mkgroup.py`). Corpus: all 161,911 builds.

**Sweep** (`bsweep.py`, sweep2.py's reading). A switch passes when every code bit is set in every use, with ≥ 3 uses.

| set | size | pass (≥ 3 uses) | pass, < 3 uses | flag | unused |
|---|---|---|---|---|---|
| group | 16,695 | **14,716** | 1,979 | **0** | 0 |
| control: identical-design proven (master codes) | 8,365 | 8,217 | 91 | 0 | 57 |
| seeded: C4 Y0 at x mod 4 ≠ 0 with his table's home row (wrong prediction) | 300 | 0 | 0 | **300** | 0 |
| seeded: first code bit moved one frame | 300 | 23 | 5 | 272 | 0 |

All 28 frame-shift seeds that pass are degenerate. In each, the moved bit landed on the code's other bit, so the seed is
the true code minus one bit. A missing bit is a completeness question, and neither check tests completeness. So every
real seeded fault (300 + 272) is flagged.

**Dual** (`bdual.py`, own77/dual/dual.py with this code set). This looks at builds where the switch's destination is
undriven: K = such builds, k = those with the code bit set (raw bits beyond the baseline). The table gives each set's
largest k/K per switch.

| set | 0 | (0, 0.1%] | (0.1%, 1%] | > 1% |
|---|---|---|---|---|
| group | **16,695** | 0 | 0 | 0 |
| control: proven | 8,361 | 4 | 0 | 0 |
| seeded his-home | 0 | 89 | 193 | 18 |
| seeded frame-shift | 270 | 22 | 8 | 0 |

**Results**
- **The group passes both checks:**
  - 14,716 switches pass the sweep with ≥ 3 uses; 1,979 more pass with only 1-2 uses.
  - None is flagged by either check.
  - All 16,695 have k = 0, cleaner than the proven controls. The 4 proven controls above 0 are edge PIPs, as in the
    #77 dual.
- **The sweep is the stronger check here:**
  - The his-home seeds are all non-zero in the dual, but 89 of them sit at ≤ 0.1%, the dual's floor at the edges.
  - The sweep flags all 300 of them.
- **The pass is not independent of how the group was chosen.** The screen that picked the group (judgefast: every
  predicted bit set in every use, k = 0) tests nearly the same thing as the sweep and the dual. So the group was bound to
  pass both, and its 0 flags add little on their own. What this run adds is the controls: they show the gates catch wrong
  border predictions (572 of 572 real seeds). Evidence independent of the corpus would be identical designs that use
  these switches, or probes at their positions.
- **What a pass doesn't show:** whether the code is complete (a bit it lacks). This is the same limit as the release
  sweep.
- The 4 certified border switches with a prediction all agree with it (`../borders`).

Local only: the group's codes, the seeded codes and the per-switch verdicts (`own77/bordval` on benny).
