# ram-comb-val: random validation of RAMs whose inputs come from LUTs, adders and pins (#106)

Worker, 1 Jan 2027, 07:36-08:39. Fresh worktree c10lp-rc106 at research/106-ram **e9893b6** (inputs per copy.txt). RAM tables loaded as
for batch 1 and the narrow run (`setup.sh`: mapping/m9kramentry.py with the results ram-in x13/x25 entry + out candidates, --switches
c10lp-bl5/out/strict_switches_goald.json; md5 entry106ram_codes 9b8c134b, m9kram_strict e5b8d092). Strict db chipdb 06c565de8d3492d3,
tables 6ee0dc248b5b141c (.fp equal).

**nextpnr:** new private build nextpnr-rc106 = the nextpnr-f1 source (c54af70 + route-caps.patch) **+ placer-region.patch**, uarch a
copy of e9893b6's nextpnr/uarch, fresh cmake build (binary sha256 d569b76fcc73a9ea). placer-region.patch was *not* in nextpnr-f1, so
batch 1 (`ram-val`) and the narrow run (`ram-narrow-val`) ran without it.

Env C10LP_GOALD=1 C10LP_RAM106=1 RV_RAM=1 RV_COMB=1, `romval.py ... --jobs 14` (`rc.sh`). Stop rule: a certified design with every
branch honoured and any difference. Records (`ramcomb_*.json`) have the refusal text cut to its last line (or the constant-pin line).
Summaries, switch counts and input kinds by `rvreport3.py`.

**Sanity (seeds 831000-831023):** 24 designs, 22 certified, 22 identical, 66 of 66 contents controls reported. Refused: rv831022 (RAM
pin D3 is constant) and rv831008 (X13_Y11, Routing design failed), as Tycho's.

**Run 1, 9-bit (RV_COMB, seeds 841000-841299): 300 designs, 254 certified, 254 identical, 0 not compared, 0 false certificates.**

**Run 2, 1- to 8-bit (RV_COMB + RV_NARROW, seeds 842000-842299): 300 designs, 276 certified, 276 identical, 0 not compared, 0 false
certificates.**

Every certified design in both runs had every RCF branch honoured and its three contents controls reported (762 of 762, 828 of 828).

| position | run 1 designs | identical | constant pin | refused, other | run 2 designs | identical | constant pin | refused, other |
|---|---|---|---|---|---|---|---|---|
| X13_Y9 | 50 | 48 | 2 | 0 | 50 | 47 | 3 | 0 |
| X13_Y10 | 50 | 46 | 4 | 0 | 50 | 44 | 6 | 0 |
| X13_Y11 | 50 | 20 | 4 | 26 | 50 | 45 | 5 | 0 |
| X25_Y9 | 50 | 44 | 6 | 0 | 50 | 47 | 3 | 0 |
| X25_Y10 | 50 | 47 | 3 | 0 | 50 | 47 | 3 | 0 |
| X25_Y11 | 50 | 49 | 1 | 0 | 50 | 46 | 4 | 0 |
| total | 300 | 254 | 20 | 26 | 300 | 276 | 24 | 0 |

Run 2 per width: see `summary_narrow_b1.json` (every width 1-8 has 32-45 designs; all refusals there are constant pins).

## Refusals by cause

- **Constant RAM pin (not supported, refused at netlist): 20 + 24.** D3 16 + 10, D2 4 + 14. Every one has the write enable from the
  LUT `we_n = d[2]`, so the written data's bit 2 is a known 1 when it is written and Yosys ties that data pin to a constant. Of the
  designs with that write enable, 20 of 40 (run 1) and 24 of 55 (run 2) were refused this way.
- **nextpnr "Routing design failed" (1 warning, 1 error): 26, all in run 1, all at X13_Y11.** The same X13_Y11 9-bit weakness as
  batch 1 (54 there). Run 2 had none: 45 of 50 X13_Y11 designs identical, the other 5 constant pins.
- No safety timeouts, nothing else.

## Per input source

Each input group draws its source per design: its register, its next value (a LUT/adder function of registers and pins), or a sum
that nothing else reads; an address or data group may also have one bit replaced by pin D. Kinds are regenerated from each seed
through `romval.ram_source` (the same draw as the run). Counts are designs (each design counts once per group).

| group: source | run 1 designs | identical | constant pin | refused, other | run 2 designs | identical | constant pin | refused, other |
|---|---|---|---|---|---|---|---|---|
| wa: register | 42 | 38 | 3 | 1 | 46 | 44 | 2 | 0 |
| wa: register, one bit from pin D | 27 | 26 | 0 | 1 | 27 | 23 | 4 | 0 |
| wa: next value (LUT/adder) | 97 | 79 | 7 | 11 | 83 | 78 | 5 | 0 |
| wa: next value, one bit from pin D | 55 | 45 | 5 | 5 | 72 | 66 | 6 | 0 |
| wa: sum nothing else reads | 43 | 36 | 3 | 4 | 44 | 39 | 5 | 0 |
| wa: sum, one bit from pin D | 36 | 30 | 2 | 4 | 28 | 26 | 2 | 0 |
| ra: register | 40 | 34 | 4 | 2 | 34 | 32 | 2 | 0 |
| ra: register, one bit from pin D | 35 | 31 | 2 | 2 | 26 | 24 | 2 | 0 |
| ra: next value (LUT/adder) | 90 | 72 | 8 | 10 | 96 | 86 | 10 | 0 |
| ra: next value, one bit from pin D | 74 | 66 | 2 | 6 | 51 | 47 | 4 | 0 |
| ra: sum nothing else reads | 37 | 29 | 4 | 4 | 46 | 43 | 3 | 0 |
| ra: sum, one bit from pin D | 24 | 22 | 0 | 2 | 47 | 44 | 3 | 0 |
| d: register | 53 | 46 | 2 | 5 | 51 | 42 | 9 | 0 |
| d: register, one bit from pin D | 27 | 22 | 2 | 3 | 32 | 27 | 5 | 0 |
| d: next value (LUT/adder) | 86 | 78 | 6 | 2 | 88 | 83 | 5 | 0 |
| d: next value, one bit from pin D | 73 | 55 | 10 | 8 | 64 | 59 | 5 | 0 |
| d: sum nothing else reads | 40 | 35 | 0 | 5 | 41 | 41 | 0 | 0 |
| d: sum, one bit from pin D | 21 | 18 | 0 | 3 | 24 | 24 | 0 | 0 |
| we: register | 109 | 100 | 0 | 9 | 99 | 99 | 0 | 0 |
| we: next value (LUT) | 191 | 154 | 20 | 17 | 201 | 177 | 24 | 0 |

Every source kind has identical designs in both runs; no kind is refused other than by the two causes above.

## Released RAM switches (1814 = entry106ram_keys heldout; 1334 of them alone)

| | run 1 | run 2 |
|---|---|---|
| used in >= 1 identical design | 501 | 476 |
| of them alone | 424 | 421 |
| used >= 3 times | 426 | 387 |
| first identical design here (not in batch 1, narrow, or run 1 for run 2) | 24 (21 alone) | 14 (14 alone) |

With batch 1 (499) and the narrow run (+22): 521 + 24 + 14 = **559 of 1814** released switches now have at least one identical design.
Switch names and use counts: `switch_uses_b1.json`, `switch_uses_narrow_b1.json` (routing switch names only, no bits).
