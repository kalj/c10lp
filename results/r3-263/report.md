# r3-263: #71 entry on by default, validation aimed by position (host benny)

Started 2026-12-23 16:48 in its own checkout ../c10lp-r3-263 (git worktree, detached at `819f6ad`), default settings (`C10LP_GOALD=1`, no `C10LP_ENTRY71` override, so the entry is on). Small gitignored inputs copied from ../c10lp/out with `cp -p` (out/exist_routed.json from ../c10lp-r3-180).

Setup (setup.sh, 16:45-16:47): the filler was stopped (fill-run/STOP, 16:43; its partial batches A 621, C 768, D 862 ended with rc=143), then `make strict-db` into the shared ../nextpnr build-strict (chipdb-10CL016.bin sha256 prefix `ac8afd0484db4bb8`), tables fingerprint `65f862128687817a` checked against `tablefp.fingerprint()`, `JOBS=8 python3 flow/sdecode.py build`: `560158 strict switches (559642 LAB pips, 516 more from pin paths) -> /home/kalle/claude-c10lp-workdir/c10lp-r3-263/out/s`. The filler then moved to 819f6ad on this build (fill-run/move263, run60-63) and runs next to this batch at nice 19.

Region per design: strictval.py has no option for these positions (SV_REGIONS only accepts boxes of out/regionscore_goald.json, which covers X1-19 / Y1-17; SV_GRID_X filters columns only), so with the coordinator's OK a wrapper, `sv263.py` (in this directory), hands each design an explicit box list and otherwise calls strictval's own `one()` / `run_design()` / `summary()` unchanged. Box lists: `boxes263.json` (edge: 324 boxes (199 small, 125 big);hole: 16 boxes (16 small, 0 big);m9k: 644 boxes (344 small, 300 big);); definitions in sv263.py's docstring. Each design's list is rotated as SV_SPREAD=1 does and pick() takes the first 6 small boxes (3x2 / 2x3), then 2 big ones (4x3 / 3x4); logic in the box, output LE anywhere (`C10LP_OUT_REGION=1,1,40,28`, as r3-262).

1. edge: `C10LP_SEED_EARLY=6 C10LP_OUT_REGION=1,1,40,28 SV_RES=out/strictval_goald_benny_r263_edge.json python3 sv263.py edge 100 183000 --jobs 10 --regions 6`
2. hole: the same with `hole 100 183100`, `SV_RES=out/strictval_goald_benny_r263_hole.json`
3. m9k: the same with `m9k 100 183200`, `SV_RES=out/strictval_goald_benny_r263_m9k.json`

Group 1's timeout 60 min, the other two 2x group 1's time (at least 20 min). --jobs 10, restarted at --jobs 6 if MemAvailable falls below 10 GB, paused below 8 GB at --jobs 6 (designs already recorded are skipped). The whole-file cross-check covers the 32 header-sum bits (#70).

| time | group | designs done | summary |
|---|---|---|---|
| 12-23 17:17 | edge | 100 / 100 | `100 fresh designs: 96 certified (96%, C2); decompiled and proven equivalent 96/96 (C5); Quartus cross-check bit-identical 96/96; false certificates 0 (C4)` |
| 12-23 17:48 | hole | 99 / 100 | `99 fresh designs: 98 certified (98%, C2); decompiled and proven equivalent 98/98 (C5); Quartus cross-check bit-identical 98/98; false certificates 0 (C4)` |
