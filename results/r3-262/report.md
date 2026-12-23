# r3-262: #71 entry end-to-end validation, flag on (host benny)

Started 2026-12-23 11:21 in its own checkout ../r3-262w/c10lp-r3-262 (git worktree, detached at `e98e1c3`), nested next to a private copy of ../nextpnr/build (r3-262w/nextpnr), so the flag-on strict chip database is built there and the shared ../nextpnr/build-strict (the filler's, flag off) is untouched. Small gitignored inputs copied from ../c10lp/out with `cp -p` (out/exist_routed.json from ../c10lp-r3-180). `C10LP_GOALD=1 C10LP_ENTRY71=1` for every step.

Setup (2 min): ok. `make strict-db NEXTPNR_DIR=../nextpnr` (private; chipdb sha256 prefix `2319c0b9e210fcbe`; tables fingerprint `11749547ac2be4af`, checked against `tablefp.fingerprint()`), `JOBS=8 python3 flow/sdecode.py build`: `560148 strict switches (559632 LAB pips, 516 more from pin paths) -> /home/kalle/claude-c10lp-workdir/r3-262w/c10lp-r3-262/out/strict_switches_goald.json`.

1. `C10LP_SEED_EARLY=6 SV_SPREAD=1 SV_GRID=8,6 C10LP_OUT_REGION=1,1,40,28 SV_RES=out/strictval_goald_benny_e71_wd20261223.json python3 mapping/strictval.py 300 180000 --jobs 10 --regions 6` (timeout 70 min)
2. `SV_MAXREG=120 C10LP_SEED_EARLY=6 SV_SPREAD=1 SV_GRID=8,6 C10LP_OUT_REGION=1,1,40,28 SV_RES=out/strictval_goald_benny_e71_big20261223.json python3 mapping/strictval.py 60 181000 --jobs 10 --regions 6` (timeout 76 min)

Next to the filler (4 strictval streams at nice 19 on the shared flag-off build). --jobs 10, restarted at --jobs 6 if MemAvailable falls below 10 GB, paused below 8 GB at --jobs 6; strictval skips designs already recorded. The whole-file cross-check covers the 32 header-sum bits (#70).

| time | batch | designs done | summary |
|---|---|---|---|
| 12-23 12:08 | wd262 | 300 / 300 | `300 fresh designs: 226 certified (75%, C2); decompiled and proven equivalent 226/226 (C5); Quartus cross-check bit-identical 226/226; false certificates 0 (C4)` |
| 12-23 12:24 | big262 | 25 / 60 | `25 fresh designs: 6 certified (24%, C2); decompiled and proven equivalent 6/6 (C5); Quartus cross-check bit-identical 6/6; false certificates 0 (C4)` |
