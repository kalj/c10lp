# Release gate for the edge entry (#74): sweep and dual with seeded controls (Tycho 31 Dec)

Rule: docs/DECISIONS.md, 2026-12-30, "Release gate for entries".

**List:** research/74-edge3 0aa0f1a (worktree c10lp-ev4).
- out/entry74_keys.json "heldout": 29,461 switches, sorted-name sha256 d5b317beecbe1382. Same list and codes as 04ac351: both files are unchanged between the two commits.
- Plus the 9 switches `entrybase.check("entry74")` opens that out/assoc_hold.json doesn't hold. Their codes are from the switch model.
- 29,470 in all. Every code equals `switchmodel.Model().bits` with C10LP_GOALD=1 C10LP_ENTRY74=1, i.e. what ev4's builds assembled.

**Checks:** `gate.py`, one pass over the whole corpus: c10lp/out/fuzz_corpus, 161,911 builds with .rbf and .route.json. 53 s on 16 workers, about 2.5 GB.
- **Sweep:** in every build whose route record uses the switch, is every code bit set?
- **Dual:** per code bit, k/K over the builds where the destination is undriven (no routed hop ends there). k counts bits set beyond the baseline build lo_quartus_0000; bits set in the baseline are excepted. As own77/dual/dual.py.
- **Strict dual** (reported, not used for the class): the destination is neither the end nor the start of a routed hop.

**Classes** (`classify.py`; `class_a.json` ... `class_e.json`):

| Class | Meaning | Switches |
|---|---|---|
| (e) | fails: a code bit clear in some use, or dual > 1% (checked first) | **1** |
| (a) | used in a certified identical design of ev1-ev4 | 7,324 |
| (b) | not (a), passes sweep and dual, >= 10 corpus uses | 22,145 |
| (c) | passes, 3-9 uses | 0 |
| (d) | < 3 uses, or no undriven case | 0 |

- 0 switches have a code bit clear in any corpus use. 2 have a nonzero dual, both <= 0.5%.
- Every switch has >= 10 corpus uses and an undriven case.
- Per wire kind and row: `groups.md`. The (a) set comes from the 27 result files of ev1-ev4: 7,325 of the list's switches were used, 1 of which is the (e).

**The (e): IO_DATAIN_X3_Y0_N1_I0 -> C4_X3_Y1_N0_I20**, one of the 9 opened switches, code (177,12,7).
- 52,381 uses, the bit set in all of them. Used in ev1-ev4 identical designs.
- The rule's dual gives k/K = 21,347 / 109,530 = 19.5%. The strict dual gives 0 / 88,183.
- `e1check.py` over all builds: the bit is set in all 52,381 builds with the IO hop, set in all 21,347 builds where a routed path starts at C4_X3_Y1_N0_I20 with no hop into it, and clear in all 88,183 builds that don't touch the wire.
- So the bit is set exactly when the wire carries a signal. The 19.5% is builds whose route record omits the X3_Y0 pad's IO_DATAIN hop, the gap ycheck.py notes, as own77's dual saw on the X3_Y0 C16 pad inputs.
- It's classed (e) by the rule as written; reclassifying it is the coordinator's call.

**Controls** (`seeded.json`; must all fail): **30 of 30 sweep seeds failed, 12 of 12 dual seeds failed.**
- Sweep seeds: the 30 busiest switches (X3_Y0 pads left out), first code bit moved to the first frame f+1, f+2, ... not already in the code.
  - In a 2,000-build trial, the plain f+1 rule made one seed a subset of its own code (C4_X3_Y1_I20 -> R4_X4_Y4_I5: (173,29,6) moved onto (174,29,6)). It passed there. The rule was changed for all 30 before the full run; 1 seed changed.
- Dual seeds: the next 12 busiest switches, code replaced by 2 random non-baseline bits set in >= 50% of a 2,000-build sample. k/K 0.48-1.0.

**Earlier results and what they hold for:**
- ev2 step 1 (results 72fe61b / abbc9bb, `../../ev2/`): companion scan and rate test of the same 29,461 at 04ac351, codes identical to 0aa0f1a.
- The 14 opened switches, which include the 9 here, are in ev2's step 1 table.
- This gate re-tests all 29,470 at 0aa0f1a and doesn't depend on them.

No decoded builds or netlists: only switch names, table code bits and counts.
