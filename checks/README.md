# checks/

Independent checkers and analyses (Kepler's track; session-roles trial, DECISIONS 2026-12-29). Rules of this directory:

- written from the docs, the README glossary and the committed records, **not** from the main flow's code, so that a
  bug in the main flow shows up as a disagreement;
- nothing here is imported by the main flow, and nothing here writes shared state (`out/`, holds, tables);
- each checker has a spec, seeded-fault controls, and is reviewed by Tycho (its author does not review it).

| Directory | Issue | What |
|---|---|---|
| `drc90/` | #90 | electrical design-rule check on a decoded design (FASM v2), with seeded-fault controls |
| `m9k106/` | #106 | block memory (F2): the contents layout learned from builds and compared with the table (written); contents, mode and port checks on FASM (specified) |
| `m9k106/route_codes.py` | #106 | measured block-route codes: per-site consistency, shared cells with the routing table, size and convergence |
| `m9k106/strip_diff.py` | #106 | which cells of a block's band differ between used and unused blocks, with no table of the block; input: per-block set-bit records (local); `--selftest`, 5 controls |
