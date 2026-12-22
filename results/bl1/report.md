# bl1 (BACKLOG items 1+2): report (host benny)

Started 2026-12-22 09:23 in its own checkout ../c10lp-bl1 (git worktree, detached at `e208a59`). My low-priority filler (4 strictval streams on the shared strict chipdb) was stopped with fill-run/STOP at 09:23 before the rebuild; it moves to `e208a59` afterwards (fill-run/movebl1). Small gitignored inputs copied from ../c10lp/out with `cp -p` (out/exist_routed.json from ../c10lp-r3-180). `C10LP_GOALD=1` for every step; not pinned (100% use until 2027-01-04).

Setup (1 min): ok. `make strict-db` (shared ../nextpnr build-strict; chipdb sha256 prefix `33df1328cc693da4`; tables fingerprint `9590688f4546c075`, checked against `tablefp.fingerprint()`), `JOBS=8 python3 flow/sdecode.py build`: `537784 strict switches (537267 LAB pips, 517 more from pin paths) -> /home/kalle/claude-c10lp-workdir/c10lp-bl1/out/strict_switches_goald.json`.

1. `C10LP_SEED_EARLY=6 SV_SPREAD=1 SV_GRID=8,6 C10LP_OUT_REGION=1,1,40,28 SV_RES=out/strictval_goald_benny_bl_wd20261222.json python3 mapping/strictval.py 300 170000 --jobs 10 --regions 6`
2. `SV_MAXREG=120 C10LP_SEED_EARLY=6 SV_SPREAD=1 SV_GRID=8,6 C10LP_OUT_REGION=1,1,40,28 SV_RES=out/strictval_goald_benny_bl_big20261222.json python3 mapping/strictval.py 60 171000 --jobs 10 --regions 6`

(next to r3-250's two corpus-check chunks, coordinator's request: --jobs 10, restarted at --jobs 6 if MemAvailable falls below 10 GB, paused below 8 GB at --jobs 6; strictval skips designs already recorded.) The whole-file cross-check covers the 32 header-sum bits (#70): every "bit-identical" below also says our assembler's header sum is right.

| time | batch | designs done | summary |
|---|---|---|---|
| 12-22 10:01 | wdbl1 | 300 / 300 | `300 fresh designs: 224 certified (74%, C2); decompiled and proven equivalent 224/224 (C5); Quartus cross-check bit-identical 224/224; false certificates 0 (C4)` |
| 12-22 10:25 | bigbl1 | 55 / 60 | `55 fresh designs: 21 certified (38%, C2); decompiled and proven equivalent 21/21 (C5); Quartus cross-check bit-identical 21/21; false certificates 0 (C4)` |
| 12-22 10:39 | bigbl1 | 60 / 60 | `60 fresh designs: 21 certified (35%, C2); decompiled and proven equivalent 21/21 (C5); Quartus cross-check bit-identical 21/21; false certificates 0 (C4)` |

| batch | rc | time | final --jobs |
|---|---|---|---|
| wdbl1 (300 whole-die from 170000) | 0 | 0 h 35 min | 10 |
| bigbl1 (60 big from 171000) | 0 | 0 h 38 min | 10 |

Lowest MemAvailable 28 GB. False certificates: none.

`valbl1.txt`:
```
537784 strict switches (537267 LAB pips, 517 more from pin paths) -> /home/kalle/claude-c10lp-workdir/c10lp-bl1/out/strict_switches_goald.json
rd170269: not certified (2 regions), 910 s
300 fresh designs: 224 certified (74%, C2); decompiled and proven equivalent 224/224 (C5); Quartus cross-check bit-identical 224/224; false certificates 0 (C4)
rd171055: not certified (2 regions), 1200 s
60 fresh designs: 21 certified (35%, C2); decompiled and proven equivalent 21/21 (C5); Quartus cross-check bit-identical 21/21; false certificates 0 (C4)
```

The shared strict chipdb stays the default built at `e208a59` (tables `9590688f4546c075`); the filler moved to it (fill-run/movebl1).

Pushed: valbl1.txt strictval_goald_benny_bl_wd20261222.json strictval_goald_benny_bl_big20261222.json. Bitstreams and per-design files stay in ../c10lp-bl1/out/sv on benny. Tracked changes left in ../c10lp-bl1: 

Done 2026-12-22 10:39.
