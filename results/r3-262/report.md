# r3-262: #71 entry end-to-end validation, flag on (host benny)

Started 2026-12-23 11:19 in its own checkout ../r3-262w/c10lp-r3-262 (git worktree, detached at `e98e1c3`), nested next to a private copy of ../nextpnr/build (r3-262w/nextpnr), so the flag-on strict chip database is built there and the shared ../nextpnr/build-strict (the filler's, flag off) is untouched. Small gitignored inputs copied from ../c10lp/out with `cp -p` (out/exist_routed.json from ../c10lp-r3-180). `C10LP_GOALD=1 C10LP_ENTRY71=1` for every step.

Setup (0 min): strictdb failed (rc=0). `make strict-db NEXTPNR_DIR=../nextpnr` (private; chipdb sha256 prefix `make: *** [Makefile:120: strict-db] Error 1`; tables fingerprint `?`, checked against `tablefp.fingerprint()`), `JOBS=8 python3 flow/sdecode.py build`: ``.

1. `C10LP_SEED_EARLY=6 SV_SPREAD=1 SV_GRID=8,6 C10LP_OUT_REGION=1,1,40,28 SV_RES=out/strictval_goald_benny_e71_wd20261223.json python3 mapping/strictval.py 300 180000 --jobs 10 --regions 6` (timeout 70 min)
2. `SV_MAXREG=120 C10LP_SEED_EARLY=6 SV_SPREAD=1 SV_GRID=8,6 C10LP_OUT_REGION=1,1,40,28 SV_RES=out/strictval_goald_benny_e71_big20261223.json python3 mapping/strictval.py 60 181000 --jobs 10 --regions 6` (timeout 76 min)

Next to the filler (4 strictval streams at nice 19 on the shared flag-off build). --jobs 10, restarted at --jobs 6 if MemAvailable falls below 10 GB, paused below 8 GB at --jobs 6; strictval skips designs already recorded. The whole-file cross-check covers the 32 header-sum bits (#70).

| time | batch | designs done | summary |
|---|---|---|---|

Setup failed; tail of the step's log:
```
python3 mapping/basegen.py --write out/lo_quartus_0000.rbf
out/lo_quartus_0000.rbf: generated from models + defaults table (no Quartus); matches the recorded build
mkdir -p /home/kalle/claude-c10lp-workdir/r3-262w/nextpnr/build-strict/share/himbaechel/c10lp
cp /home/kalle/claude-c10lp-workdir/r3-262w/nextpnr/build/nextpnr-himbaechel /home/kalle/claude-c10lp-workdir/r3-262w/nextpnr/build-strict/
C10LP_STRICT=1 python3 nextpnr/c10lp_arch_gen.py /home/kalle/claude-c10lp-workdir/r3-262w/nextpnr out/chipdb-strict.bba
Traceback (most recent call last):
  File "/home/kalle/claude-c10lp-workdir/r3-262w/c10lp-r3-262/nextpnr/c10lp_arch_gen.py", line 736, in <module>
    sys.exit(main())
             ~~~~^^
  File "/home/kalle/claude-c10lp-workdir/r3-262w/c10lp-r3-262/nextpnr/c10lp_arch_gen.py", line 291, in main
    from himbaechel_dbgen.chip import Chip, NodeWire, PinType
ModuleNotFoundError: No module named 'himbaechel_dbgen'
make: *** [Makefile:120: strict-db] Error 1
```

Done 2026-12-23 11:19 (not run).
