# checks/

Independent checkers and analyses (Kepler's track; session-roles trial, DECISIONS 2026-12-29). Rules of this directory:

- written from the docs, the README glossary and the committed records, **not** from the main flow's code, so that a
  bug in the main flow shows up as a disagreement;
- nothing here is imported by the main flow, and nothing here writes shared state (`out/`, holds, tables);
- each checker has a spec, seeded-fault controls, and is reviewed by Tycho (its author does not review it).

| Directory | Issue | What |
|---|---|---|
| `own77/` | #77 | static bit ownership of the feature-bit table (shared bits, identical codes), with controls |
