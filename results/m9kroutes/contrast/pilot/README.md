# m9k-contrast (#106) step 2: pilot (benny, 31 Dec 00:36–00:55)

**Builds** (`pilot.py`, `run.sh`, plan `plan_pilot.json.gz`):
- 541 forced builds, one RCF fit each, in copies of 272 kept measurement work dirs. No m9k-holdout build is used.
- 132 s at 22 workers (median 5 s per fit: a refit, not a compile).
- 33 "errors" are plan errors, not Quartus failures: the segment to replace was not a literal run of lines in the RCF block (branch points).
- Every forcing type is read back from the build's own back-annotation (`run.json`).

**Destinations:**
- 12 control inputs (CI).
- The 10 control-input lines that also end other nets (Tycho's falsifiers, `multi_dest_lines.json`).
- 8 local lines (LL).

**Forcing types:**
- A: u made to end an address net, the clock moved to another line into d.
- B: another source into u.
- H: the same hop in another layout.
- LL: another source into d.

**(A) refusals.** In 119 of 128 partly honoured A builds, Quartus accepted the route **to** u and refused at the `dest = ( ..., PORTAADDR[k] )` line after u. So u cannot reach that address port. No message id: the fitter reports "Error on line N in Routing Constraints File" without one.
- Single-destination lines: 0 of 70 A builds put u on a port ("(A) not applicable").
- Multi-destination lines: 7 of 68 did.

**Rule** (`analyse.py`), starting from each hop's step-1 code:
- AND over the forced builds where the hop is present (B, H);
- minus OR over builds where u is driven but not into d (honoured A);
- a cell is removed for "d driven by another source" only if it is set in ≥ 90% of ≥ 5 such builds over ≥ 3 sources (H3).

The first version (`pilot_analysis_v1_wrong_rule.json.gz`) subtracted every cell set in other-source builds. That removes the cell two-hot codes share between sources and emptied 4 codes; it was not used for the verdict.

| Group | forcings honoured | hops → regular (1–2 cells) | gate |
|---|---|---|---|
| CI, multi-destination lines | 131/211 (62%) | **10/10** | **PASS** |
| LL | 98/115 (85%) | **8/8** (v2: 6/8, 2 empty) | **PASS** |
| CI, single-destination lines | 121/215 (56%) | **2/12** | **FAIL** |

**What is left in the 10 single-destination CI codes** (all into control input I0; block offsets, frame - F[X] and unrolled - ROW[Y]'s):
- Most hold (-9,-46) and/or (-4,-45/-46) plus one or more per-line cells.
- Those cells stay set when another source drives u (B: 8–16 forced uses each) and in other layouts (H).
- They are clear when another source drives d (no cell reached 90% over the 5–6 other-source builds).
- So they belong neither to the hop into u nor to the layout, and nothing separates them from u -> I0 by this method. They look like a 3-cell code structure of the I0 input mux (shared cells (-9,-46) / (-4,-46) plus a per-line cell); that is a question for Kepler, not a certified finding.
- Two codes (X25_Y12 I68, X13_Y19 I71) became regular through B.

**LL, corrected 31 Dec ~01:05 (v3).** The two "empty" LL codes of v2 were an artefact of the rule. v2 subtracted every cell set in builds where u was driven elsewhere, including builds where d was also driven by another source, which removes cells shared between sources. Control B (another source into d must have a different code) caught it at 86/89.
v3 subtracts only builds where u is driven and d is undriven; builds with d driven by another source go to the H3 rule only. Pilot LL is 8/8 regular under v3; the CI rows are unchanged. v2 is kept as `pilot_analysis_v2_superseded.json.gz`. Controls: see ../ll/.
