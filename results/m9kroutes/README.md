# M9K route corpus with random pins (#106 F2 step 1; benny, 2026-12-30)

`mapping/m9kroutes2.py` (research/106 f277a04, merged into master): rom2 builds at all 56 M9K sites × 7 layouts ×
18 pin draws (seeds 7000–7017) = **7,056 builds, all ok**. Each build moves the five pins (A, B, C, D, Q) to package
pins drawn from its seed (the 65 pins mapping/iomux.py found honoured, minus the Vidor's own). route.json and .rbf stay
on benny (c10lp-m9k/out/m9kroutes2, out/tmp/rcf_m9k2).

`m9kroutes2_counts.json`: per site, `builds` and `hops` = block hop → number of builds routing it. A block hop is one out
of the M9K's output buffer (`M4K_BUFFER → R4 / C4 / LOCAL_INTERCONNECT`) or into the block (`→ M4K_*`). Hop names
only, no bits.

**Spread** (126 builds per site)

| | Hops | ≥ 10 uses | ≥ 5 uses | < 5 uses |
|---|---|---|---|---|
| All 56 sites | 8,564 | 2,861 (33.4%) | 5,461 | 3,103 |
| Output hops (M4K_BUFFER →) | 7,250 | 2,721 | | |
| Into the block (→ M4K_*) | 1,314 | 140 | | |

- Per site: 136–168 hops, 22–45% of them with ≥ 10 uses (median 34%).
- Pilot, same 2 sites × 28 builds: random pins 113 / 119 hops vs fixed pins 64 / 45 (zen's m9kroutes.py design).
- Discovery: new hops first seen per draw were 3,425, 1,385, 902, … down to ~80 per draw at draw 18. The set is close
  to saturated, but has a long tail (1,167 hops seen in exactly 1 build).
- Projection if the use rate stays the same: 2× builds → ~64% of hops with ≥ 10 uses; 3× → ~70%; 4× → ~77%.

## Block-route codes (#106 F2 step 2; benny, 2026-12-30)

Measured on all **17,248 builds**: rom2 rounds 1 + 2 (14,112 builds, seeds 7000–7035) and rom2p (3,136 builds, seeds
7100–7107; address counter and enable LUT placed in random real LABs near the site). Code: `mapping/m9kcodes.py`
(output side) and `mapping/m9kcodes_in.py` (input side) at research/106 **c178768** (window + control B below; earlier
versions b0db342 = master 322094f). Rule: per hop, the window cells set in every build using it, minus the cells set in
builds where the destination is undriven (same site first, up to 300). Cells are (frame, byte, bit); hop names, cell
positions and use counts only, no bitstreams.

| File | Content |
|---|---|
| `m9k_codes_out.json.gz` | output side, flat `{hop: {uses, undriven, cells}}`: hops out of `M4K_BUFFER` |
| `m9k_codes_in.json.gz` | input side, same form: hops into `M4K_*` or into the local interconnect of X13 / X25 |
| `m9k_codes_controls.json` | controls A and B for both sides |
| `m9k_consist.json` | per kind (hop with the site removed): equal / superset / subset / other across sites |

**Windows.** Output side: the model's window for the hop's destination. Input side: the M9K column and the LAB
columns either side (X13: frames 471..837, X25: 1143..1505), rows y−3..y+3. With the M9K column alone and ±2 rows,
1,963 of 6,515 input hops with ≥ 10 uses had an empty code; the wider window gives 1,746 of them a code, 217 stay
empty, and no code found before loses a cell.

**Controls** (both pass):
- A, undriven: a fake hop made of same-site builds where the destination is undriven (left out of its undriven set)
  must come out empty. Output 5/5 empty, input 5/5 empty.
- B, other source: for 5 hops with ≥ 10 uses and a non-empty code, the most-used other source into the same
  destination with a non-empty code must differ. Output 2/2 differ (3 of the 5 have no such other source), input 4/4.
  An empty real code counts as "not measured": the first input run compared empty with empty and failed 0/4.

**Code sizes**

| Side, uses | Hops | empty | 1 cell | 2 cells | 3 | 4 | ≥ 5 |
|---|---|---|---|---|---|---|---|
| Output, ≥ 10 | 4,114 | 4 | 3 | 3,915 | 118 | 64 | 10 |
| Output, ≥ 3 | 5,771 | 4 | 4 | 5,467 | 192 | 91 | 13 |
| Input, ≥ 10 | 6,515 | 217 | 2,078 | 3,491 | 421 | 175 | 133 |
| Input, ≥ 3 | 15,563 | 472 | 4,660 | 8,050 | 1,189 | 618 | 574 |

**Consistency across sites** (≥ 10 uses at a site): output 334 kinds the same at every site, 59 differ, 44 seen at one
site only; per site 3,776 equal, 91 superset, 35 subset, 155 other. Input 495 the same, 253 differ, 318 one site; per
site 5,300 equal, 569 superset, 52 subset, 59 other. Input supersets are mostly the wider window taking in cells of the
neighbouring LABs' own use; this is a screening figure, not a verdict.

**Timings** (benny, next to other jobs): output side 1 min 22 s on round 1 and ~2 min on all builds; input side 4 min
on round 1 (bytewise) and ~6 min on all builds with the wider window; consistency < 10 s.

## Ownership subtraction and row-residue keying (#106; benny, 2026-12-30 21:40)

After Kepler's check (#106, comment 8231584119): `mapping/m9kown.py` (research/106 **186edc4**) removes from each code
every cell the routing table (checks/own77/export_bits.py at master 20dfaa0, 1,151,247 PIPs) gives to a certified PIP
of a different destination; each changed hop keeps a `removed` list (cell, owning PIP). `m9kconsist.py --ymod4` keys
kinds also by the destination row mod 4.

| File | Content |
|---|---|
| `m9k_codes_out_own.json.gz` | output codes after the subtraction |
| `m9k_codes_in_own.json.gz` | input codes after the subtraction (screening, no class claims) |
| `m9k_consist_own_ymod4.json` | consistency of both, keyed by (kind, column, y mod 4), per site split by code size |

**Output side** (≥ 10 uses, 4,114 hops): 130 of the 192 oversized codes become 2-cell, 62 stay 3+; none of the 3,915
two-cell codes changes. The 3 one-cell codes become empty: M4K_BUFFER_X13_Y{9,13,21}_N0_I12 → R4_X10_Y*_N0_I22, whose
only cell is a shared cell of LOCAL_INTERCONNECT_X12_Y*_N0_I32, the next hop's destination in all 25–27 builds using
them (R4_X10 I22 → LI_X12 I32). Their own code lies outside the window: **not measured**, not an empty code.
Sizes after: 2 cells 4,045 / 3: 35 / 4: 22 / ≥ 5: 5 / empty 7 (4 empty before).

**Input side** (screening): 122 oversized codes become 2-cell, 594 stay 3+, 63 two-cell codes lose a cell, none emptied.

**Consistency, output, keyed by (column, y mod 4)**: before the subtraction 3,921 sites equal, 58 superset, 43 subset,
7 other (keyed by column only: 3,776 / 91 / 35 / 155). After: 3,988 equal, 19 superset, 17 subset, 2 other; of the
2-cell codes 3,952 equal and 13 subset; 637 kinds the same at every site, 22 differ.
