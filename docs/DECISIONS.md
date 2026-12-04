# Decisions toward goal C (full reliability)

Choices that trade strictness against progress, each with its evidence, how the established open toolchains handle
the same question, and how to undo it. Project X-Ray (Xilinx 7-series), Prjtrellis (Lattice ECP5) and IceStorm
(Lattice iCE40) are the anchors: working toolchains, used for years.

**How those projects establish trust, in short:** a switch code is learned per *tile type* (a kind of tile: logic,
interconnect, I/O; mirrored left / right variants are separate types) and applied to every tile of that type. X-Ray
and Trellis generate many random designs over the whole chip and solve each bit's meaning statistically (in effect
pooling all positions of a type); positions are not measured one by one. Their safety net is end to end: IceStorm
decompiles bitstreams and proves them equivalent to the source in Yosys; X-Ray and Trellis report every bit no
database entry explains ("unknown bits").

| Date | Decision | Evidence | The anchor projects | Undo |
|---|---|---|---|---|
| 2026-12-01 | Switch codes accepted **per position class** (x mod 8, y mod 4; special columns / edge rows separate), identical at >= 3 positions | strict per-position measurement saturated (278 hops after ~8,000 fits) | per tile type, applied to every tile of the type; in Intel's terms all LABs are one type, so our classes are **stricter** than their practice; justified because this chip's layout repeats with those periods (line-select codes differ by class: 36% identical) | — (the basis) |
| 2026-12-03 | Driver reference distance **3 model rows** (was 5) | every earlier entry reproduced; none of 1,154 new entries misses a switch-model cell; at 0 rows a code came out empty | a measurement-method parameter; X-Ray's solver likewise needs enough distinct samples to separate bits, and rejects ambiguous ones | `drvanalyse.py`: `>= 3` -> `>= 5` |
| 2026-12-03 | Codes that disagree with the switch model are **held out** of strict use until checked directly (5 neighbour links) | 71 of 76 equal the model; 5 shifted | X-Ray / Trellis don't accept a bit whose solution is ambiguous or contradicted | `out/measured_class_hold.json` |
| 2026-12-03 | Strict placement **leaves LE13 / LE15 out** | they never use local feedback in ~33,000 Quartus builds (each other LE: hundreds of times, on its own line) | the databases model only what the vendor tools are seen to use; unseen paths are absent | `nextpnr/region_row.py` |
| 2026-12-03 | **Corners pooled** over the regular position classes (the user's decision) | keys accepted in 2+ classes: 463 of 467 identical everywhere; the 4 exceptions all in column X29 (a special column, kept separate); all 2,122 per-class entries equal their pooled code | the same as their per-tile-type practice, and still more cautious (>= 3 positions in >= 2 classes, special columns separate, contradictions logged) | `out/measured_corner_pooled.json`; watched: `out/corner_pooled_broken.json` |
| 2026-12-03 | Pin path library hops **no longer count as proven** (correction) | the first strict certificate (pins) was false: Quartus's build of the same routing differed in 6 bits, all from the model's code for a pin path's R24 -> R4 hop | X-Ray / Trellis take every bit from the database, none from the vendor's routes alone; a route Quartus used proves the path is legal, not its encoding | — (a fix, not a trade-off) |
| 2026-12-03 | Long-wire hops (pin paths) accepted by **correlation over the corpus**, per position: the cells set in every build that routes the hop and in none where its target wire is unused; >= 6 builds, two halves must agree, 200 negatives | on the hop behind the false pins certificate it gave exactly Quartus's one cell (and none of the model's 5 wrong ones) | this **is** X-Ray's method (segmatch: tags vs bits over many specimens) | `out/measured_iopath.json` (certify.Strict reads it separately) |
| 2026-12-03 | Correlation codes must be **local**: all cells within one LAB's area | lock's regress: a code with a second cell 140 frames away (a fixed continuation's line select); every strictly accepted table code is local | X-Ray's segbits are per tile: a tag's bits lie within its tile's frames by construction | `iomatch.local()`; 77 codes in `out/measured_iopath_hold.json` |
| 2026-12-04 | Pooled corners **refined: only in classes where the turn exists** (correction to the 2026-12-03 pooling) | cnt_sclr's cross-check: a pooled C4 -> C4 code offered in a class where Quartus never routes that turn was refused; codes stay class-independent, existence doesn't | X-Ray / Trellis: which pips exist is defined per tile type; only the bits are learned | drop `exists_in` (`flow/certify.py`), or the pooled table entirely |
| 2026-12-04 | Two **fixed bundles** count as measured configuration (made explicit): D5's block-input-mux codes (`out/d5mux.json`, the last hop of every output path) and the global clock tree's 34 cells (`out/clockmodel_blink24p_from_blink24q_global.json`, from Quartus builds) | identical in every cross-checked design so far (all strict certificates and regress 7 / 7 bit-identical) | like X-Ray's / Trellis's per-tile defaults and required features: recorded settings of unknown meaning, replaced by rules as they are explained | to drop: certify would refuse every design (all use the clock and D5) |

The end-to-end safety net the anchor projects rely on is planned here as R5 (decoder with unknown-bit report,
decompile and equivalence proof) and R6 (300 strict-certified designs cross-checked by Quartus).
