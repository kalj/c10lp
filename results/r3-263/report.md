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
| 12-23 17:49 | hole | 100 / 100 | `100 fresh designs: 99 certified (99%, C2); decompiled and proven equivalent 99/99 (C5); Quartus cross-check bit-identical 99/99; false certificates 0 (C4)` |
| 12-23 18:17 | m9k | 100 / 100 | `100 fresh designs: 100 certified (100%, C2); decompiled and proven equivalent 100/100 (C5); Quartus cross-check bit-identical 100/100; false certificates 0 (C4)` |

| group | rc | time | final --jobs |
|---|---|---|---|
| edge (183000) | 0 | 29 min | 10 |
| hole (183100) | 0 | 32 min | 10 |
| m9k (183200) | 0 | 27 min | 10 |

Lowest MemAvailable 41 GB. False certificates: none. Shared chipdb sha256 prefix at the end: ac8afd0484db4bb8 (start ac8afd0484db4bb8).

Per group (certified designs; entered switches = keys of out/entry71_codes.json in the design's recorded switches; target pclass = mapping/indegree.pclass of the switch's target node):

| group | designs | certified | identical | false | designs using >= 1 entered switch | distinct entered switches | by target pclass (distinct) | uses by target pclass |
|---|---|---|---|---|---|---|---|---|
| edge | 100 | 96 (96%) | 96 | 0 | 8 | 6 | interior 6 | interior 9 |
| hole | 100 | 99 (99%) | 99 | 0 | 33 | 27 | hole 23, interior 4 | hole 45, interior 5 |
| m9k | 100 | 100 (100%) | 100 | 0 | 55 | 77 | interior 53, next to M9K / mult 24 | interior 66, next to M9K / mult 25 |

All groups: 105 distinct entered switches used (of 21601). The 21601 entered switches (out/entry71_codes.json) by target pclass: edge 1,102, hole 499, interior 16,056, next to M9K / mult 3,944.

`val263.txt`:
```
560158 strict switches (559642 LAB pips, 516 more from pin paths) -> /home/kalle/claude-c10lp-workdir/c10lp-r3-263/out/strict_switches_goald.json
rd183089: not certified (7 regions, budget), 1200 s
100 fresh designs: 96 certified (96%, C2); decompiled and proven equivalent 96/96 (C5); Quartus cross-check bit-identical 96/96; false certificates 0 (C4)
rd183170: certified in 6,13,8,14, equivalent True, cross-check IDENTICAL, 947 s
100 fresh designs: 99 certified (99%, C2); decompiled and proven equivalent 99/99 (C5); Quartus cross-check bit-identical 99/99; false certificates 0 (C4)
rd183283: certified in 14,8,16,11, equivalent True, cross-check IDENTICAL, 1077 s
100 fresh designs: 100 certified (100%, C2); decompiled and proven equivalent 100/100 (C5); Quartus cross-check bit-identical 100/100; false certificates 0 (C4)
```

Pushed: val263.txt strictval_goald_benny_r263_edge.json strictval_goald_benny_r263_hole.json strictval_goald_benny_r263_m9k.json, sv263.py, cov263.py, boxes263.json, run.sh, setup.sh. Bitstreams and per-design files stay in ../c10lp-r3-263/out/sv on benny. Tracked changes left in the worktree: 

Done 2026-12-23 18:17.

## Group 1b: inside pclass's edge band (added at the coordinator's request, 2026-12-23 ~17:25)

Group 1's entered switches all targeted pclass "interior" (mapping/indegree.pclass counts only x <= 1, x >= 38, y <= 1, y >= 25 as edge; many cells of group 1's boxes, X2-4 / X37 / Y2-3, are interior). Group 1b: 100 wd designs, seeds 183300+, boxes entirely inside that band: `edge1b: 443 boxes (351 small, 92 big)` (the usual 3x2 / 2x3 / 4x3 / 3x4 in X38-40 and Y25-28, plus 1x3..1x6 in column X1 and 3x1..6x1 in row Y1, where a 2-wide box would leave the band). sv263.py and cov263.py were extended for it (run.sh had finished; the edge / hole / m9k lists are unchanged, checked), boxes263.json now holds all four lists; driver run1b.sh.

`C10LP_SEED_EARLY=6 C10LP_OUT_REGION=1,1,40,28 SV_RES=out/strictval_goald_benny_r263_edge1b.json python3 sv263.py edge1b 100 183300 --jobs 10 --regions 6`: rc 0, 32 min (timeout 3482 s = 2x group 1), final --jobs 10, lowest MemAvailable 42 GB.

`100 fresh designs: 91 certified (91%, C2); decompiled and proven equivalent 91/91 (C5); Quartus cross-check bit-identical 91/91; false certificates 0 (C4)`

False certificates in group 1b: none.

Per group, all four (certified designs; entered switches = keys of out/entry71_codes.json in the design's recorded switches; target pclass = mapping/indegree.pclass of the switch's target node):

| group | designs | certified | identical | false | designs using >= 1 entered switch | distinct entered switches | by target pclass (distinct) | uses by target pclass |
|---|---|---|---|---|---|---|---|---|
| edge | 100 | 96 (96%) | 96 | 0 | 8 | 6 | interior 6 | interior 9 |
| hole | 100 | 99 (99%) | 99 | 0 | 33 | 27 | hole 23, interior 4 | hole 45, interior 5 |
| m9k | 100 | 100 (100%) | 100 | 0 | 55 | 77 | interior 53, next to M9K / mult 24 | interior 66, next to M9K / mult 25 |
| edge1b | 100 | 91 (91%) | 91 | 0 | 15 | 10 | edge 4, interior 6 | edge 5, interior 11 |

All groups: 110 distinct entered switches used (of 21601). The 21601 entered switches (out/entry71_codes.json) by target pclass: edge 1,102, hole 499, interior 16,056, next to M9K / mult 3,944.

Done (with group 1b) 2026-12-23 18:50.
