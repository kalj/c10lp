# #77 whole-corpus code sweep (benny, 2026-12-29)

Table: `checks/own77/export_bits.py` at 4e382ac, default tables, before 63c95ca. Scope: every certified PIP with a code,
486,692 of them; 476,243 are used somewhere in the corpus. Corpus: all 161,911 builds in `out/fuzz_corpus`. For each
build that uses a PIP (consecutive nodes of a `.route.json` path), each code bit is read in the raw `.rbf`. No zone
filter and no baseline subtraction apply. Only counts leave benny: `sweep_flags.json` has, per flagged PIP, the uses,
the uses with all / some / none of the code set, and the clear count per code bit.

- Flagged (a code bit clear in at least one use): **28 PIPs**, 17 of them with every code bit clear in every use.
  - 15 are `LE_BUFFER_X30 -> R4_X26`, "measured for its class": the X30 anchor (already held in 63c95ca).
  - 13 are "measured here (correlation)" codes on long-wire hops (C4->C16, R4->C16, R4->R24, C16->R4_X0).
- Controls:
  - The identical-design-proven rim switches (r3-296..300): 4,551 used in the corpus, 0 flagged.
  - Seeded wrong codes (4 PIPs, first bit moved one frame): 4 of 4 flagged.
