# #106 paired ROM run: old vs new nextpnr (Tycho, 31 Dec)

**Question:** does nextpnr/placer-region.patch (research/106-small 5fce0b2) help? The patch makes the placer check that a swapped-out cell stays in its region.

**Setup**
- **old:** `nextpnr-rom`, the pinned build: route-caps.patch, sources equal to nextpnr-f1. Worktree c10lp-rom at 4dcba17. Binary sha256 554bed41943a6e9a.
- **new:** `nextpnr-rom2`, a copy of nextpnr-rom plus placer-region.patch (`placer-region.patch` here). Worktree c10lp-rom2 at 5fce0b2, which is 4dcba17 plus that patch file only. Binary 69bf46d56e9b8f38.
- **Only the patch differs:** after the patch, only one object was rebuilt (placer1.cc.o, of 44).
  - A rebuild of nextpnr-rom2 without the patch is not byte-identical to old (f075fc23928364be): 27 embedded build paths differ (nextpnr-f1 vs nextpnr-rom2).
- **Same inputs on both sides:** tables f48d2c3826fcea93, strict chip database 79cd3ab4f5bcef8f, normal 58af17afc5862bcb. The decoder gate passed in both worktrees.
- **Settings:** C10LP_GOALD=1, C10LP_ENTRY106=1, no prefer, no RV_PARTIAL, romval defaults (NPNR_PAR=2, 4 seeds, 4 rounds, 900 s nextpnr safety timeout).
- **Own binary each:** a sampler logged every nextpnr process's executable and working directory every 20 s (`logs/binaries_by_worktree.txt`). Each worktree ran only its own binary.

**Pilot:** seeds 350100-350109, 10/10 certified and identical with both binaries, 0 different.

**Main run:** seeds 351000-351299, 300 designs with each binary, `--jobs 7` per binary, 09:58-11:32 (5,614 s).

## Result

**0 certified designs differ from Quartus's build** (either binary). Every certified design is identical with all branches honoured.

| | old | new |
|---|---|---|
| certified (= identical) | 258 | 263 |
| not certified | 42 | 37 |
| of which timeout (900 s nextpnr safety timeout) | 32 | 28 |
| of which a net that doesn't route | 6 | 5 |
| of which refused (decode incomplete) | 4 | 4 |
| median time per design | 16 s | 17 s |
| total time (sum over designs) | 33,319 s | 30,063 s |
| ready sites (of 37) with no identical design | 1: X25_Y14 | 2: X25_Y14, X25_Y27 |

A timeout counts as a failure and stays in the pairs. Five old designs and one new design are counted as timeouts although their record names a net. Their run reached the 900 s safety timeout in a later round, and the record keeps only the last lines (`seconds` ≥ 900).

**Pairs (same seed, same site):**

| | new certified | new not |
|---|---|---|
| **old certified** | 255 | 3 |
| **old not** | 8 | 34 |

Per site, only the sites where the two builds don't both certify every design (the other 24 sites: both certified every design):

| Site | both | only old | only new | neither |
|---|---|---|---|---|
| X13_Y3 | 6 | 0 | 0 | 2 |
| X13_Y8 | 4 | 1 | 1 | 2 |
| X13_Y12 | 7 | 0 | 1 | 0 |
| X13_Y16 | 3 | 0 | 0 | 5 |
| X13_Y20 | 7 | 0 | 0 | 1 |
| X13_Y22 | 7 | 0 | 0 | 1 |
| X13_Y23 | 7 | 0 | 1 | 0 |
| X13_Y24 | 6 | 0 | 2 | 0 |
| X25_Y14 | 0 | 0 | 0 | 8 |
| X25_Y18 | 4 | 0 | 0 | 4 |
| X25_Y23 | 3 | 0 | 3 | 2 |
| X25_Y25 | 5 | 1 | 0 | 2 |
| X25_Y27 | 0 | 1 | 0 | 7 |

Full per-site counts are in `paired.json` "per site". Each uncertified design with its reason and time is in `paired.json` "old"/"new" "uncertified" and in `res_m_*.json`.

- **The patch fixes some routing failures:** 8 pairs certified with new only, mostly quick routing failures of the old build at X13_Y23/X13_Y24 and timeouts at X25_Y23.
- **It also loses 3:** X13_Y8 refused, X25_Y25 timeout, X25_Y27 a net that doesn't route.
- **Net:** +5 designs (258 -> 263). Neither binary removes the timeouts.

## The timeouts (`timeouts.txt`, `churn.json`)

**Where:** 60 timeouts in total. 54 have a parseable router log (`timeouts.txt`, one line each), and all of them are router1 (the default) runs. The timeouts are at X25_Y14 16/16 runs, X25_Y27 11/16, X13_Y16 10/16, X25_Y18 8/16, X25_Y25 5/16, X25_Y23 2/16 + the later-round ones, X13_Y20 2/16. All other ready sites have 0.

**What the router is doing:** placement is done in about a second. Router1 is then left with 1-5 arcs and rips up and reroutes at about 0.3 s per arc route. The route-caps cap of 5,000 arc routes would need about 1,600 s, so the 900 s safety timeout always fires first and the whole design fails.
- In 13 of the 54, the other seed of the same pair had routed. A timeout on one seed stops the design (npnr_io: "the result would depend on the machine's speed").

**Which nets:** 8 timed-out runs were reproduced with the new binary, the same seed, the same pre-place inputs and `--debug`, capped at 400 arc routes. In all 8 the placement checksum equals the timed-out run's. The designs, one per site plus a second at X25_Y14: rv351045 and rv351008 (X25_Y14), rv351048 (X25_Y18), rv351030 (X13_Y16), rv351092 (X25_Y27), rv351200 (X25_Y23), rv351164 (X25_Y25), rv351218 (X13_Y20).
- **Not data outputs.** In all 8, the nets routed over and over are the ROM's address inputs A[1]..A[8], each driven straight from a register. A[0] (through its pass-through LUT ra0) appears in 3 of them.
- **The contested wires** are the M9K site's own local input wires (ML2/ML3/ML4/ML5/ML7/ML8/ML38) and the R4 lines next to the site that feed them.
- **Ways in:** A[1]..A[8] all share one pool of 10-17 such wires per site (m9k_strict.json "ports"). The pool is fed by 19-37 distinct R4 lines (m9k_strict.json "lines").
  - The timeout sites sit at the low end: 19-25 lines. Most other sites have 25-37.
  - It is not a clean separator: X13_Y15, X13_Y19 and X13_Y25 have 21-23 lines and no timeouts.

No bitstreams, no decoded bits: only design names, sites, our own netlist net/pin names, nextpnr wire names and counts.
