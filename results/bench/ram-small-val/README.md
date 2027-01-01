# ram-small-val: random validation of RAMs of 16 to 256 words (36x256 layout) (#106)

Worker, 1 Jan 2027, 08:58-09:49. Fresh worktree c10lp-rs106 at research/106-ram **81493d5** (inputs per copy.txt). RAM tables as
for the earlier RAM runs (`setup.sh`: m9kramentry with the results ram-in x13/x25 entry + out candidates, i.e. the pushed X13 file,
not the c5 one; --switches c10lp-bl5/out/strict_switches_goald.json; md5 entry106ram_codes 9b8c134b, m9kram_strict e5b8d092).
Strict db chipdb 06c565de8d3492d3, tables 6ee0dc248b5b141c (.fp equal). nextpnr-rs106 = a copy of nextpnr-rc106 (c54af70 +
route-caps + placer-region, uarch as 81493d5): binary d569b76fcc73a9ea checked in build/ AND build-strict/, before and after
`make strict-db`. C10LP_GOALD=1 C10LP_RAM106=1 RV_RAM=1 RV_SHALLOW=1, `romval.py ... --jobs 14` (`rs.sh`), a fresh RV_RES file per
run (the driver refuses an existing one). Stop rule: certified, every branch honoured, any difference. Records (`ramsmall_*.json`)
with the refusal text cut to its last line; summaries by `rvreport4.py` (rvreport3 + per words).

**Sanity (RV_SHALLOW, seeds 833000-833011):** 12 designs, 12 certified, 12 identical, 36 of 36 contents controls; as Tycho's.

**(a) RV_SHALLOW, seeds 843000-843299: 300 designs, 297 certified, 297 identical, 0 not compared, 0 false certificates.**

**(b) RV_SHALLOW + RV_COMB + RV_NARROW, seeds 844000-844299: 300 designs, 281 certified, 281 identical, 0 not compared, 0 false
certificates.**

Every certified design had every RCF branch honoured and its three contents controls reported (891 of 891, 843 of 843).
Regenerating each design from its seed (`romval.ram_source`) gives the recorded width and words for 600 of 600.

| position | (a) designs | identical | refused | (b) designs | identical | constant pin | refused, other |
|---|---|---|---|---|---|---|---|
| X13_Y9 | 50 | 50 | 0 | 50 | 48 | 2 | 0 |
| X13_Y10 | 50 | 50 | 0 | 50 | 48 | 2 | 0 |
| X13_Y11 | 50 | 48 | 2 | 50 | 47 | 3 | 0 |
| X25_Y9 | 50 | 50 | 0 | 50 | 48 | 2 | 0 |
| X25_Y10 | 50 | 50 | 0 | 50 | 45 | 5 | 0 |
| X25_Y11 | 50 | 49 | 1 | 50 | 45 | 5 | 0 |
| total | 300 | 297 | 3 | 300 | 281 | 19 | 0 |

| words | (a) designs | identical | refused | (b) designs | identical | refused (all constant pin) |
|---|---|---|---|---|---|---|
| 16 | 52 | 52 | 0 | 61 | 60 | 1 |
| 32 | 62 | 60 | 2 | 53 | 49 | 4 |
| 64 | 62 | 62 | 0 | 55 | 51 | 4 |
| 128 | 65 | 64 | 1 | 61 | 55 | 6 |
| 256 | 59 | 59 | 0 | 70 | 66 | 4 |

| width | (a) designs / identical | (b) designs | identical | refused (all constant pin) |
|---|---|---|---|---|
| 1 | | 40 | 40 | 0 |
| 2 | | 33 | 33 | 0 |
| 3 | | 31 | 29 | 2 |
| 4 | | 40 | 35 | 5 |
| 5 | | 41 | 39 | 2 |
| 6 | | 32 | 29 | 3 |
| 7 | | 40 | 39 | 1 |
| 8 | | 43 | 37 | 6 |
| 9 | 300 / 297 | | | |

## Refusals by cause

- (a): nextpnr "Routing design failed" 2 (rv843044 X13_Y11 32 words, rv843260 X13_Y11 128 words); nextpnr's 900 s safety timeout 1
  (rv843191 X25_Y11 32 words). No other cause.
- (b): constant RAM pin (not supported, refused at netlist) 19: D2 10, D3 9. All 19 have the write enable `we_n = d[2]` (19 of the
  53 designs with that write enable), as in ram-comb-val. No route failure, no timeout (longest design 61 s).
- Per input source in (b) (`summary_b.json`, regenerated from the seed): every kind has identical designs; no refusal but the
  constant pin.

## Released RAM switches (1814)

| | (a) | (b) |
|---|---|---|
| used in >= 1 identical design | 474 | 459 |
| of them alone | 400 | 403 |
| first identical design here (not in ram-val, ram-narrow-val, ram-comb-val, or (a) for (b)) | 4 (3 alone) | 5 (5 alone) |

With the earlier runs (559): **568 of 1814** released switches now have at least one identical design.

## Cell check on the worker's 288 narrow builds with D < 512 (Tycho, 1 Jan 08:55)

`x36check.py`, `x36check2.py` with lib/m9kblock.py at 81493d5 on c10lp-rn106/out/builds `__ramp-sdpn*` with D < 512 (8 sizes x
36, 48 per position); counts in `cellcheck_summary.json` (no cell lists).

- (-3, -10) is set in 288 of 288; in the 512-word builds in 0 of 1,836 (1,656 sdpold + 180 narrow Dx512).
- `read(ram=True)`: layout 36x256 in 288 of 288, mode "dual old" in 288 of 288, 0 "config bit ... expected" problems (the only
  problems are "set bits without a name": no route cells were passed as owned).
- Unnamed set cells (neither contents nor RAM_NAMED) in >= 90 % of a position's builds:
  - (-7, -31), at all six positions (48 of 48): WE's line-11 route cell, not configuration. In the 1,800 sdpold builds it is set
    in 1,699 of 1,699 with WE routed on line 11 and clear in 101 of 101 with WE on line 9; every narrow build routes WE on line 11.
  - frames F+261..+265 at X13_Y11 (7) and X25_Y10 (10): set in 44-48 of 48 here but in 42-79 % of the 512-word builds at the same
    position, varying by build: route or logic cells of the placed design, not configuration.
- So X36_MODES["dual old"] with the named cells explains every configuration cell seen in these 288 builds.
