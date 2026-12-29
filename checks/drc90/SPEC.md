# Electrical design-rule check on a decoded design (#90)

## Purpose

The certificate says: every PIP is in the strict table, the bitstream decodes with no unknown bits, and the
decompiled netlist is equivalent to the source. All three lean on the feature tables. This check asks a question
that needs no table: **is the set of things switched on electrically sane?** It reads a decoded design as FASM v2
(`docs/FASM_NAMES.md`) and uses only *what* is on, never which bits turn it on. A wrong feature table that decodes
a stray bit as some PIP will usually show here as a second driver or a wire nobody drives.

It is a necessary condition, not a proof: a design can pass and still be wrong (a PIP decoded as a different,
equally plausible PIP). It cannot replace the equivalence proof; it is a different net under it.

## Input

FASM v2 lines: PIPs `<dest>.<src>`; LE features `LAB_X_Y.LE<n>.<...>`; `LAB_X_Y.CLKDIRECT`. Bundles without an
electrical model here (`CFG.`, `BASELINE.`, `CLOCK.`, `OUTPATH.`, `PERIPH.`) are skipped. Anything else is refused
(E8), as is any `RAW.*` bit.

## Rules

| Rule | Severity | Statement | Why it is electrical |
|---|---|---|---|
| E1 two-drivers | error | a wire, LE input port or mux output has two different sources switched on; also `FEEDBACK` together with a source on DATAC | contention: two buffers drive one node |
| E2 floating-source | error | a wire that something reads has no path back to a driver (LE output, pin input, clock root); a loop with no driver counts as floating | a floating node feeds logic: undefined value, possible crowbar current in the reading buffer |
| E3 driven-driver | error | an LE output, pin input or local line is the destination of a PIP | a PIP drives against a buffer's output |
| E4 dead-le-output | error | an LE output is read, or an output select is on, but that LE has neither a LUT nor a register | the "output select pointing at an unused LE" of the task |
| E5 undriven-input | error | the LUT function depends on an input with nothing switched onto it, and neither carry nor register feedback explains it; `FEEDBACK` without a register | the "LUT input used but undriven" of the task |
| E6 no-clock | error | a register in a LAB with neither `CLKDIRECT` nor a `BLK_CLK_BUF` PIP | a register that never clocks, or clocks from a floating line |
| E7 no-control | error | an LE uses ENA / SCLR / CLRN and the LAB has no `LAB_CONTROL_MUX` PIP | a control input reading a floating line |
| E8 unknown-feature | error | an uninterpretable line, a LUT without a valid permutation, a `RAW.*` bit | fail closed |
| W1 unused-input | warning | a source is switched onto an input the function ignores | harmless electrically; often a sign of a wrong mask or permutation |
| W2 stub | warning | a routing wire is driven and nothing reads it | an antenna: harmless, but Quartus does not leave them, so worth counting |

## Assumptions (please confirm or correct; each came from the docs or from the committed example, not from code)

- **A1.** `LE_BUFFER_X_Y_N0_I<k>` is an output of LE `k & ~1` of that LAB (even: one output, odd: the other).
  Inferred: in `docs/fasm_example_cnt_en.fasm` every LE_BUFFER read maps to a configured LE under this reading.
- **A2.** `LOCAL_LINE_X_Y_N0_I<j>` is the local line of LE `2j`. Inferred the same way: the reading `I = n` gave 7
  dead outputs in the example, `I = n / 2` gives 0.
- **A3.** With `FEEDBACK`, the LE's own register reaches physical input DATAC (RESULTS.md: "inputs from the LE's
  own register use the internal feedback path"; in the example all 20 `FEEDBACK` LEs have exactly DATAC as their
  one dependent input with no source).
- **A4.** In a carry LE (`CIN.CHAIN`), DATAC comes from the chain and DATAD may be unconnected (#98: reads 1).
- **A5.** An unconnected LUT input reads a constant, so E5 is "the function depends on a constant the netlist did
  not ask for"; the flow is assumed never to rely on that outside A3 / A4. If it does (a tied-off input), E5 needs
  that case named in the FASM.
- **A6.** `GLOBAL_CLK_H_*` is the clock tree's root. The clock bundles (`CLOCK.*`) are not modelled.

## Not covered (stated, not hidden)

- Which bits implement a feature (by design), so two features sharing a bit, or a bit owned by nobody (#77).
- The carry chain's own wiring between LEs, the clock tree's bundles, the output path bundle, the periphery.
- Second-path contention inside a LAB ("a driver onto a block-wide line could fight another driver", RESULTS.md):
  `OSEL.SECOND_PATH<p>` is parsed, but which line each `<p>` drives is not in the docs. With that mapping, a rule
  "two LEs of one LAB drive the same second-path line" belongs here; it is the most valuable missing rule.
- Bidirectional wires: a PIP pair `a.b` and `b.a` both on is caught only when it leaves a wire with two sources
  or a loop with no driver.

## Controls (`test_drc.py`)

The committed example passes with 0 errors and 0 warnings. Sixteen seeded faults, each flagged by its rule: a
second driver on a routing wire and on a LUT input (E1); a used LUT input with its source removed (E5); a read wire
with its driver removed, and a loop with no driver (E2); the output of an empty LE read, and an output select on an
empty LE (E4); a PIP into an LE output (E3); a register with no clock (E6); an enable with no control-mux source
(E7); feedback without a register (E5) and with a second source (E1); an unknown feature and a raw bit (E8); a
source on an ignored input (W1); a stub (W2).

## Run over the committed records (`drc_records.py`, at master 3954e1f)

The records list each design's PIPs, not its LE features, so only E1 / E2 / E3 apply there.

| | |
|---|---|
| designs with a PIP list (every `out/strictval*.json`) | 25,472 (25,471 certified) |
| PIPs checked | 2,122,087 |
| findings | **0** |
| control: one second driver seeded into each design | 25,472 of 25,472 flagged |

The LE rules (E4-E7) have so far run on one design, the committed example. They need the FASM of the validation
designs: `python3 checks/drc90/drc.py out/*.fasm` where the files are.
