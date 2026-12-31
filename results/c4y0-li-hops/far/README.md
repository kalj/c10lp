# C4 Y0 -> LI Y1: half-B far search (Kepler #74 condition 1; Tycho, 31 Dec)

No far search had been run for these hops before: `corpus_check*.py` did sweep + dual only. This is the first one.

**Method** (`farLI.py`, same rules as `../../c4y0-drivers/review/farB.py`): every hop with a class code and ≥ 3 half-B uses (2,457).
- AND over all half-B uses (up to 1,000), whole frame range, baseline removed.
- Each cell set in all uses and not in the class code is counted over 300 half-B builds with the destination line undriven.
- far = 0/300; near miss = 1–3 (≤ 1%).
- Cells owned by a certified PIP into another destination are listed apart.

**Result:** 27 hops with far cells, 4 with near misses only, 2,426 clean.

| Far cells by position (relative to the destination) | Cells |
|---|---|
| destination LAB column, row-1 band | 9 |
| destination LAB column, elsewhere | 7 |
| left of it, row-1 band | 7 |
| left of it, elsewhere | 12 |
| right of it, elsewhere | 1 |

Far cells on the destination side may be companions (the line's onward LUT-input hops). They are not called part of any code. They put the hop out, and each hop lists them in "far cells relative to the destination" (frame - destination column f0, unrolled - row-1 origin).

**Entry** (`entry_candidates_far.json.gz`): e5baf75's file plus "far cells (half B)", "near misses (half B, <= 1% of undriven)", "half-B far uses".
- "in" needs ≥ 10 held-out uses: corpus uses, since the codes were measured on probe builds. 3–9 is "thin".
- A hop with no far search (< 3 half-B uses) is out.

| Of the 2,449 previously "in" | Hops |
|---|---|
| **in** | **2,370** (3 of them with near misses) |
| thin | 28 |
| out: far cells (half B) | 27 |
| out: no far search | 24 |
