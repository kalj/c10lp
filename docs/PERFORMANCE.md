# Tool time and memory (#61)

Measured on the coordinator (16 threads, 31 GB) with goal-D settings (`C10LP_GOALD=1`). Memory is the peak total RSS
of the whole process tree (workers included), sampled every 0.5 s. Several tools share the whole-die tile walk cache
(`lib/stwalk.py`); a warm cache makes them several times faster than a cold one, so a cold first run after a table
change takes longer than the warm figures below.

| tool | when | time | peak memory | notes |
|---|---|---|---|---|
| `make strict-db` | after any table change | 53-165 s | 2.2 GB | single process |
| `flow/sdecode.py build` (JOBS=8) | after any table change, after strict-db | 12 s warm, ~200 s cold | 5.9 GB | ~0.6 GB per worker |
| `flow/sdecode.py build` (JOBS=4) | | 13 s warm | 3.5 GB | |
| `mapping/muxcheck.py` | after a model / table change (writes the mux rule's list) | 597 s | 1.6 GB | single core: a candidate for a pool |
| `mapping/coverage.py` | D1 figures | 38 s warm, 79-650 s cold | 1.0 GB | after the key_of fix (2026-12-16) |
| `flow/examples_check.py` | tripwire | 108 s | 2.6 GB | |
| `mapping/residue.py --decoder --jobs 10` | #60 analysis | | killed the machine with two other analyses (2026-12-16) | run alone |
| `mapping/strictval.py` (whole die, `--jobs 3`, early stop) | validation | ~43-58 s per design | | refused designs dominate; `C10LP_SEED_EARLY=6` saves ~20% |

**Rules of thumb:** at most one analysis above 5 GB at a time on the coordinator; `sdecode build` with JOBS=4 is as
fast as with 8 on a warm cache and uses 40% less memory.
