# Source proof (snetlist.prove_source) on the saved carryflow netlists, 31 Dec

The pairs are the source and the synthesized netlist of every design of the carryflow batches p5, m5, c0, g4b and g4m: 1,099 distinct pairs. Refused designs are included. No Quartus or nextpnr was run in this check; netlists and decoded bitstreams stay local.

## Totals per prover commit

| prover (research/100-bench) | pairs | proven | failed | out of time | not compared | different |
|---|---|---|---|---|---|---|
| 021b2ca, load ~25 | 1,099 | 1,029 | 14 | 42 | 14 | 0 |
| 021b2ca, second pass on the 70, load ~10 | 70 | 0 | 18 | 40 | 12 | 0 |
| 4062e7f, the 70 (stopped at 69) | 69 | 0 | 18 | 40 | 11 | 0 |
| 3289424 + a missing "import tempfile" patched in the harness, the 70 | 70 | 70 | 0 | 0 | 0 | 0 |
| a665c92, the 70 | 70 | 70 | 0 | 0 | 0 | 0 |

- **No design went from proven to anything else on any commit, and none came out "different".**
- **The 70 left by 021b2ca:** all are SV_GEN=5 designs (m5 / p5 / c0). Every one has a register that starts at a nonzero value, against 348 of the 630 SV_GEN=5 pairs that 021b2ca proved.
  - 3289424's cause fits: such a register is stored inverted, so its pairing needs "the inverse of another register".
- **a665c92 leaves 0 unproven:** median 3.3 s per design, max 10.7 s.
- **The machine's load moved verdicts (021b2ca):** on the quieter second pass, 4 of the 70 went from "out of time" to "failed" and 2 from "not compared" to "out of time".
  - "Out of time" is an accepted note and "failed" is a refusal. So the busier machine was the more permissive one (#113).
- **Through the full flow with Quartus on a665c92:** 5 of the 70 plus m5 rd520031, 307, 313 and c0 rd520031 are all certified and identical to Quartus's build.

## Controls: one reachable LUT-mask bit flipped, must not be proven

| prover | mutants | different | failed | out of time | proven | proven, pattern can occur |
|---|---|---|---|---|---|---|
| 021b2ca | 100 | 88 | 8 | 1 | 3 | 0 |
| 3289424 (harness patch), stopped | 41 | 35 | 5 | 0 | 1 | 0 |
| a665c92 | 50 | 38 | 9 | 0 | 3 | 0 |

- Each mutant flips one bit of one cyclone10lp_lcell_comb mask, in a cell not fed by cin. The bit agrees with the cell's constant inputs.
- Every proven mutant was checked with `lutreach.py` (this folder): the flipped bit's input pattern cannot occur, even with all registers free. So those proofs are right.
- The 021b2ca three were also checked by the coordinator's own SAT run.
- The proven mutants:
  - 021b2ca: c0 rd520076, m5 rd520370, m5 rd520221;
  - 3289424: m5 rd520163;
  - a665c92: m5 rd520168, rd520048, rd520163.

## The 70 seeds

c0 rd520003, c0 rd520010, c0 rd520012, c0 rd520031, c0 rd520033, c0 rd520042, c0 rd520044, c0 rd520048, c0 rd520080, c0 rd520084, m5 rd520031, m5 rd520033, m5 rd520042, m5 rd520044, m5 rd520048, m5 rd520080, m5 rd520084, m5 rd520103, m5 rd520109, m5 rd520134, m5 rd520142, m5 rd520151, m5 rd520163, m5 rd520168, m5 rd520181, m5 rd520185, m5 rd520203, m5 rd520204, m5 rd520212, m5 rd520218, m5 rd520226, m5 rd520228, m5 rd520231, m5 rd520234, m5 rd520257, m5 rd520276, m5 rd520280, m5 rd520290, m5 rd520294, m5 rd520307, m5 rd520313, m5 rd520348, m5 rd520354, m5 rd520369, m5 rd520374, m5 rd520389, m5 rd520403, m5 rd520439, m5 rd520442, m5 rd520449, m5 rd520458, m5 rd520474, m5 rd520477, m5 rd520497, m5 rd520502, m5 rd520504, m5 rd520514, m5 rd520515, m5 rd520541, m5 rd520555, m5 rd520557, m5 rd520562, m5 rd520572, m5 rd520575, m5 rd520579, m5 rd520589, m5 rd520595, p5 rd520003, p5 rd520010, p5 rd520012
