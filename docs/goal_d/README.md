# Goal D: solved class codes, how they are accepted, and the files

Goal D: one mode, the whole chip (STATUS.md, criteria D1-D6). Switch codes are solved per position class from many
builds (Project X-Ray / Prjtrellis practice, docs/DECISIONS.md 2026-12-11) and used by certify only with
`C10LP_GOALD=1` (not the default), and there only where the code also equals the switch model's cells.

## Pipeline

1. **Specimens:** the Quartus corpus (the coordinator) and fuzz builds (`mapping/rcffuzz.py`, on the worker):
   random designs that force nets through unverified switches, routes back-annotated. Readers skip each frame's CRC
   bytes (2026-12-11; `tests/test_reader_crc.py`).
2. **Index and solve:** `mapping/classsolve.py index`, `solve`. A key = (u kind, u index, dx, dy, v kind, v index,
   class of v's LAB, `+spine` if the switch straddles a clock spine). A code: cells set with every specimen, none of
   the background, local to one LAB area, LUT cells and the source LE's configuration subtracted, at most 4 cells.
3. **Acceptance:** `mapping/holdout.py`: builds held out from solving, split by sha256 into a selection half (a key
   needs >= 3 uses at >= 2 positions and no failure) and an untouched evaluation half (the residual error);
   Quartus's corrections replayed, also blind; a "missing" use next to an R24 / C16 hop is inconclusive and keeps
   the key out; a key whose code another routed input left exactly is out.
4. **Merge:** `mapping/mergesolved.py coordinator=... worker=... --solved coordinator=... --solved worker=... --reject
   ...`: every key accepted by at least one machine, except keys whose machines' codes differ, keys another machine
   solved differently (issue #32), equal codes into one mux, and keys rejected by the whole-window check or an
   evaluation half. Output: `out/measured_classsolve_accepted.json` (`accepted_by`, `heldout_uses_by`) and
   `out/mergesolved_conflicts.json`.
   The released table: `mergesolved.py --release` (its inputs are recorded in the script); `--release --check` compares it with
   the files in `out/` (#117, `tests/test_merge_release.py`).
5. **Checks on Quartus's own bitstreams:** `mapping/wwcheck.py` (every set or cleared cell around an accepted switch
   explained by the strict decoder; failing keys rejected by the merge).
   `--goalc` runs the same check on goal C's class codes (line selects, drivers) with the goal-C decoder (issue #7);
   the report lists, per key, the uses the check couldn't judge (`keys inconclusive only`, issue #27), which
   `mapping/tiersample.py --from` can sample for direct measurement; a tier sample's result is also a
   `--reject` input of the merge (keys measured wrong or doubtful stay out: `out/tiersample106.json`).
6. **Tiers and coverage:** `mapping/coverage.py` prints the chip-wide figures in STATUS. "Two tests" = measured /
   rules, or a solved code accepted from two data sources: Quartus's own corpus (the coordinator solves with
   `C10LP_SOLVE_SOURCE=corpus`, no fuzz builds) and fuzz builds (the worker). The data source counts, not the machine
   (the user's decision, 2026-12-13); `mergesolved.py` records `sources` beside `accepted_by`.
   Agreement between two fuzz campaigns is reported as "replicated", not as a second test (the user's decision,
   2026-12-12). The one-machine tier's error rate is bounded by a directly measured random sample
   (`mapping/tiersample.py`: forced routes, control builds through the same source).

## Files

| file | what |
|---|---|
| `out/measured_classsolve.json` | the coordinator's solve (corpus + its own fuzz builds) |
| `out/classsolve_accepted_coordinator.json`, `out/holdout_report_coordinator.json` | its accepted keys, its failing keys and uses |
| `out/classsolve_worker.json`, `out/classsolve_accepted_worker.json`, `out/holdout_report_worker.json` | the worker's campaign A (fuzz builds; the builds stay on the worker) |
| `out/classsolve_accepted_worker_b.json`, `out/holdout_report_worker_b.json` | campaign B (independent seeds; "replicated", not merged) |
| `out/measured_classsolve_accepted.json`, `out/mergesolved_conflicts.json` | the merge and its conflicts |
| `out/wwcheck_report.json`, `out/wwcheck_report_prev.json` | the whole-window check's failing keys (the last run and the one before: a key that failed once stays rejected; both go to the merge as `--reject`) |
| `out/coverage.json` | the last coverage walk (per hop kind; why each unverified switch is unverified) |
| `out/wwcheck_goalc_report.json` | the whole-window check of goal C's class codes |
| `out/validated_switches.json` | the switches and keys the validation record exercised (`mapping/valswitches.py`, issue #5) |
| `out/walk_*.pkl` (untracked) | the shared tile walk (`lib/stwalk.py`, issue #23), keyed by the tables and the code |
| `holdout_worker_r*.txt`, `measurehop_r*.txt` | the worker's outputs, per run |

The worker's runs, their commits and outputs are in the private queue (docs/WORKER.md); RESEARCH_LOG.md records each.
