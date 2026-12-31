# RAM inputs (#106): switches into the M9K block's lines at the RAM positions (31 Dec, benny)

**Goal (Tycho):** enough evidence at six positions (X13 and X25, rows Y9, Y10, Y11) for every input pin of a 512x9 RAM to have a way in.

**Builds (step A):**
- research/106-ram ae005aa, build type `ramp:sdpold:SITE:SEED` (write port A, read port B, old data), seeds 200-499 per position: 1,800 builds, all ok.
- Each build is lib/xdev.py plus Quartus's routing back-annotation (mapping/m9kcorpus.one).
- Even seeds measure, odd seeds test.
- Bitstreams and the lists of their set bits stay on benny.

## X13 (Y9, Y10, Y11): step C, the ROM entry's procedure

The procedure is the one of `../../m9kroutes/in_entry/` on these builds. `scripts/conv.py` writes the builds' routes in the m9kroutes2 format.

1. **Codes:** mapping/m9kcodes_in.py, unchanged, on the 450 even-seed builds: per hop, the window cells set in every use, minus those set in up to 300 builds with the destination undriven (same site first). At least 3 uses.
   - 1528 input hops measured. Code sizes: 1 cell 549, 2 cells 928, 3 43, 4+ 8.
   - Controls: an undriven fake hop comes out empty (5/5), and another source into the same line differs (5/5): **pass**.
   - Unlike the ROM entry there is no contrast step: one layout, no oversized codes taken further. One-cell codes are left out.
2. **Sweep and dual** on the 450 odd-seed builds (`scripts/raminhold.py`, a copy of m9kport/inhold.py), 2-cell codes only:
   - every code cell is set in every test use (at least 3);
   - per cell k/K over the test builds of all sites with the destination undriven.
   - Result: {"LOCAL_INTERCONNECT: passed": 771, "LOCAL_INTERCONNECT: too few": 135, "M4K_LEFT_CONTROL_INPUT: passed": 16, "M4K_LEFT_CONTROL_INPUT: too few": 6}. **No sweep flag, no dual above 0.**
3. **Pooled far test, controls, claims, third cell** (`scripts/rampool.py`, a copy of m9kh-run/pool3.py, MODE in), on all 900 builds.
   - Class key: (source kind, source I, dx, dy, destination kind, destination I, column), **pooled over the three rows** (pool3's key had y mod 4).
   - n-1 rule over the 3 rows. Claims are made against all measured codes, these RAM codes included.

| verdict | hops |
|---|---|
| LOCAL_INTERCONNECT: in | 152 |
| LOCAL_INTERCONNECT: out: class too small to pool (< 3 sites or < 10 other-site uses) | 306 |
| LOCAL_INTERCONNECT: out: held: a claim by another hop's code is untested | 29 |
| LOCAL_INTERCONNECT: out: third cell (out as a 2-cell code) | 6 |
| LOCAL_INTERCONNECT: thin | 278 |
| M4K_LEFT_CONTROL_INPUT: out: class too small to pool (< 3 sites or < 10 other-site uses) | 13 |
| M4K_LEFT_CONTROL_INPUT: thin | 3 |

- **In: 152** switches into the block's lines: X13_Y9 47, Y10 54, Y11 51; from R4 86, from C4 66.
- **Classes:** 156 pooled. All have equal codes over the three rows and **no surviving cell**. 0 classes have codes differing between rows.
- **Controls:** {"all sites: back": 156, "all sites, 3 sites: back": 156, "all but one: back": 156, "all but one, 3 sites: back": 156}.
- **Claims:** {"no evidence": 62, "contradicted": 8}. 29 hops are held because a claim by another hop's code is untested.
- **Third cell:** 6 hops are out as 2-cell codes.
- **Write enable** (LOCAL_INTERCONNECT -> M4K_LEFT_CONTROL_INPUT I11): no switch has enough uses (13 out as too small to pool, 3 thin). The forced builds of step B are for these.

**Stop rule (Tycho):** a switch whose code differs between rows, or that reads set in a build that doesn't use it, is left out and listed, never repaired. At X13 neither occurs: no class has codes differing between rows, and no switch has a dual above 0.

`x13_entry_candidates.json.gz`: the same format as `../../m9kroutes/in_entry/entry_candidates_v3.json.gz` (class code, sweep, dual, uses, witness builds, pooled far test with rates, verdict and reason per hop).
