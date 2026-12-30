# Tool time and memory (#61)

Measured on the coordinator (16 threads, 31 GB) with goal-D settings (`C10LP_GOALD=1`). Memory is the peak total RSS
of the whole process tree (workers included), sampled every 0.5 s. **Caveat (2026-12-28, #103):** summed RSS counts shared pages (libraries) once per process, so for runs with many Quartus processes it overstates several times (a probe chunk: 31.3 GB summed RSS, at most 11.7 GB used machine-wide); figures from then on are summed PSS. Several tools share the whole-die tile walk cache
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

## Run log (one line per long run)

A standing record, reviewed in each retro ("tools and workflow: anything slow or wasteful this period?"; refinement 2026-12-26). One line per run longer than ~15 minutes or above ~5 GB: what, size, time, peak memory. Anything that keeps coming up becomes a targeted issue (#61's closing comment).

| date | run | size | time | peak memory | notes |
|---|---|---|---|---|---|
| 2026-12-25 | `tiersample --pack 5` (probe chunk) | 501 probes | 55 min (was ~4.5 h unpacked) | | packing: ~5x fewer builds |
| 2026-12-25 | probe builds after the JVM limit (`_JAVA_OPTIONS`) | 2 runners x 8 workers | 28 builds/min (was 12) | | quartus_map CPU 29.4 -> 7.7 s |
| 2026-12-26 | `rcffuzz run` aimed builds (#56) | 2 x 650 builds | ~50 min | ~8 GB | 98% of forced nets honoured |
| 2026-12-26 | `classsolve index` (#56, aimed builds only) | 2,695 builds | ~2 min | | |
| 2026-12-26 | `classsolve solve --keys` + `holdout.py` (#56) | 1,000 keys | ~10 min | | |
| 2026-12-26 | `tiersample` unpacked, no-path retry | 419 probes | ~1 h planning, single core | 3.5 GB | candidate for a targeted issue if it recurs |
| 2026-12-26 | `tiersample --pack 4 --workers 2` (A/B test) | 8 probes | ~6 min | 12 processes, ~14.6 GB | process count above --workers: candidate |
| 2026-12-26 | `strictval.py` whole die, `--jobs 6` | 300 designs | 29 min | | |
| 2026-12-26 | `modecmp.py` E2 baseline (#85), `--jobs 6` | 260 designs x 2 modes | ~1 h | | strict median +6..+14 s per design -> #88 |
| 2026-12-27 | `sdecode.py` one strict decode (#88: normalised table cached) | 1 design | 4.3 -> 2.6 s | 48 MB cache file | cold 5.5 s once per table change |
| 2026-12-27 | `snetlist.py` proof, staged by depth (#88) | 145 designs | 4.8 -> ~0.2 s (143 at depth 2) | | 2 fall through to depth 10 |
| 2026-12-27 | `c10lp_netlist.py` certified output starts cached (#88) | 1 design | netlist step 0.9 -> 0.1 s | | strict build without Quartus 8.9 -> 8.0 s |
| 2026-12-27 | decode alongside certify; rule bundles cached per LAB (#88) | 1 design | certified build without Quartus 8.0 -> 5.7 s | | developer flow 2.7 s |
| 2026-12-28 | `tiersample --farspan 4 --pack 5 --workers 8` (#56 probe chunk, flag-on) | 459 probes | 44-45 min | main process <= 5.1 GB; machine <= 11.7 GB used (PSS-correct sampling) | the earlier 32 GB was summed RSS; not memory-bound (#103) |
| 2026-12-28 | corpus check (benny, r3-276 / 278 / 280 / 281) | ~470 muxes per chunk | 25-35 min per chunk | ~14.5 GB per process (the whole index) | 3 in parallel = 3 of 32 threads: memory-bound (#103) |
| 2026-12-28 | corpus check on the memory-mapped index (benny, r3-281 chunks 23-51; mmindex.py, e3c53e3) | ~470 muxes per chunk | ~12-15 min per chunk | per process ~7.2 GB own (PSS anon) + the 9.5 GB index shared (file-backed): 4 chunks ~36 GB total vs ~60 GB before | 6 in parallel instead of 3; chunk01 byte-identical to the pickle run; conversion 15 s (#103) |
| 2026-12-30 | `mapping/m9kcodes.py` block-route codes (#106), zen's 1,176-build corpus | 1,999 hops | ~40 min -> 11 s | | numpy bitwise AND / OR on window bytes instead of a per-bit loop, and only the 300 undriven builds used are read (the list comprehension read all, then kept 300); output identical (0 of 1,999 codes differ) |
| 2026-12-30 | tripwire (table rebuild after a hold change), zen under load ~15 | full tables | sdecode build 973 s, strict-db 665 s, chipdb 654 s (+ examples) | | ~8 per day; target of the incremental rebuild (only changed PIPs re-certified; chipdb skipped when it doesn't depend on the change) |
| 2026-12-30 | table tripwire, hold-only change, after the walk fixes (#107 step 1) | full tables | 512 s (sdecode build 322, strict-db 62, chipdb 44) vs ~15 min | | the 'all' walk keyed without certifier inputs and kept per goal (the test suite's goal-C walk had evicted goal D's); remaining: the strict walk (#107 step 2) |
| 2026-12-30 | strict walk after a membership-only change (#107 step 2), 12 jobs, worktree proof | 59 / 60 hops changed, 57 / 32 of 963 LABs re-walked | 29 s / 20 s vs ~200 s full | | only LABs that asked about a changed hop are walked again; a code change still walks everything; daily cross-check adds ~207 s |
