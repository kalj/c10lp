# Round of 1,000 C4->R4 class keys (Karl, 1 Jan: timed, reusable feature bits, interior only)

Written and hashed before the run (2 Jan 05:47; the run started 05:47:59). Nothing here becomes a certificate: the evidence rule is Karl's decision. Feature bits stay on benny; this branch gets counts and PIP names only.

## Pool and selection
- Pool (pool.py 0b9c86531019cec6): missing C4->R4 PIPs (seen, minus certified on master 1895d23, minus #56's entry), both wires x 3-36 and y 2-27, and (C4 wire's X, R4 wire's Y) a LAB position (the one tile the certificate walk lists a C4->R4 PIP in). 86,574 PIPs in 18,637 keys. The list itself stays local (POOL_local.json 46d8a9b2af24d269).
- The round: the 1,000 keys with the most PIPs, ties by smallest PIP name. 15,880 PIPs, smallest key 12.
- Selection (sel.py 19902dcb60e7ca0c, seed 20270110; key/SEL.json e63efab8fef2c4c7, not read by the run):
  - 998 keys get 3 new positions, as far apart as the key allows (greedy farthest points on v's position).
  - 2 keys were measured in the C4->R4 reuse test; their 5 positions count as measured, no new probe.
  - Audit: 300 keys drawn, one further PIP each (not one of its 3 positions), measured in the same runs and blind to the run.
  - hops.json e4b7bd76b95d2ae9: 3,294 PIPs (2,994 positions + 300 audit), shuffled, in 5 chunks of 658-659.

## Runs
Per chunk two runs side by side: A (--nets 20 --pack 5), B (--nets 30 --pack 4), --builds 10 --controls 4 (10 planned to keep 8), 12 workers, VARY=1, #56's routed file, worktree at master 1895d23. Seeds 1150N1 / 1150N2. run.sh 6bc36d7bba08fcdc.
- Judge pjB8.py (a2776f3b): an answer needs at least 8 honoured builds and 4 controls, and no far bit; frame CRC bytes dropped. Then xref both ways (a flag is refuted only by an honoured build of the other run with the bit off and the answer bits set).
- Bits set in all honoured builds and in some but not all controls are listed and explained before an answer counts.
- Watchdog: per process timeout 8,400 s (2x the ~70 min estimate per chunk); memwatch stops a process over 16 GB. Whole-round estimate ~6 h (about 70 min per chunk); wall time per stage goes into logs/driver.log (TIMING lines).

## What counts (fixed now)
- **Class measured**: all 3 positions answered (in at least one run), all equal relative to v's anchor, and no unrefuted flag. Two answered and equal: listed apart as "two positions". Any disagreement: the class is out, listed.
- **Audit**: each audit PIP's answer compared with its class's bits at its own position. Reported as equal / missing a bit / has more / other / not answered, per key. 0 of 300 wrong bounds the per-key error below about 1% at 95%.
- **Covered by the rule**: a PIP of the round counts only if all three hold:
  1. its class is measured (above);
  2. check (b) variant 2, frozen (cconf2.py 1c59c868, with cconf.py f50a8ebb), says "agree" with 2 or more corpus builds at the PIP's own position;
  3. its target wire has a certified PIP into it (master 1895d23).
- The report gives the whole chain from 15,880 down to that number: keys not measured (no answer / two positions / disagreement / flag), then per PIP: fewer than 2 corpus builds, no certified PIP into v, v2 undecidable, v2 unexplained bit, v2 predicted bit off.
- **Points per day** = covered PIPs / 11,562 / days, where days = the round's wall time (selection to report) / 24 h. The wall time per stage is reported beside it.

## Added after the start (2 Jan ~06:10, Tycho / Kepler #84); the fixed definition above stays
- **A stricter build count, as a second line**: 3 or more corpus builds, or 2 builds whose drivers of the source wire differ AND whose continuations out of the target wire differ. Before the run, over the round's 15,880 PIPs: the present count (≥ 2 builds) and the stricter one by group:
  | | ≥ 2 builds and stricter | ≥ 2 builds, not stricter | < 2 builds |
  |---|---|---|---|
  | not hole, certified PIP into v | 14,868 | 243 | 515 |
  | not hole, no certified PIP into v | 158 | 5 | 6 |
  | hole (an end in or next to X1-10, Y14-20) | 85 (70 with a certified PIP into v) | 0 | 0 |
- **Hole PIPs are reported apart, as not coverable for now**: 85 PIPs in 45 keys.
- **v3 of check (b)** (code reading (a), see reuse-c4r4/README.md): only certified routed PIPs may explain. Judged on the audit PIPs beside v2; the count of PIPs whose verdict changes goes in the report.
- **v3 frozen** (2 Jan ~06:10, before any of the round's answers are read): cconf3.py sha256 01da54bf = cconf2.py (v2, 1c59c868) with one change: routed PIPs explain box bits only if certified on master 1895d23. The fixed "covered" definition above uses v2; v3 is reported beside it, with the count of PIPs whose verdict differs.
- The 2 development false rejections of v2 (C4->R4 reuse): each has 1 corpus build and 1 unexplained cell in the +1 ring with no routed PIP's model bits near it; one build routes an unpriced rim PIP out of v. Read as "needs a probe", not a flaw; no change to v2 or v3.

## Added after the round (2 Jan 12:43, after the probe answers were read, BEFORE any corpus-check (v2 / v3) output was read)
- **Flaw in the frozen analyse.py (f29692a9)**: it measured every answer against v's tile. A C4->R4 PIP lives in tile (C4's X, R4's Y) (c10lp_arch_gen.tile_pips). Where the frame gap between the C4 and R4 columns differs from one position to another, the same bits look shifted. Under the frozen rule 345 keys "disagree". In every one both runs agree at each position, and the answers differ between positions by a constant frame shift (-10 frames in 680 position pairs, -258 in 10, no row change).
- **The one-line change**: analyse_tile.py (sha256 080f7355) = analyse.py with C4->R4 answers anchored at the tile (C4's X, R4's Y). It was made **after reading the answers**. Its outputs go to tile/ and covt/; the frozen outputs (classes.json, audit.json, cov/) are kept.
- Frozen: measured 648, two positions 7, disagreement 345; audit 200 equal, 98 class disagreement, 2 class two positions, 0 wrong; 10,486 PIPs to the corpus check. Tile: measured 993, two positions 7, disagreement 0; audit 298 equal, 2 class two positions, 0 wrong; 15,768 PIPs to the corpus check. The audit no longer counts as blind for the tile version.
- **Rule for the tile anchoring to count (Tycho, 2 Jan ~12:45), fixed before any v2 / v3 output is read.** The own-position corpus check is the blind test:
  - tile anchoring is confirmed if v3 on covt/ shows 0 predicted bits off and 0 unexplained bits that survive a look at the case (every such case listed, none dropped);
  - one surviving case stops C4->R4 reuse until it is explained;
  - the frozen version is the control: where its prediction differs from the tile version's, v3 must reject it. The report gives how many it rejects, accepts and can't decide. If it accepts many, the check can't tell the two apart and the confirmation is worth little.
- Read so far: no v2 / v3 output (the four corpus checks were started at 12:38 and none had written output when this note was written).
- Not part of this: no table entry and no certificate; the evidence rule is Karl's.
- **Split by column gap (Tycho 2 Jan ~12:48), fixed 12:48 before any v3 output is read** (no corpus-check output existed at 12:47). The reuse tests never tested reuse across different column gaps: in every key the offset was the same at all positions. So the v3 chain on covt/ is reported in two groups:
  - (a) PIPs with the same gap (C4's column frames to R4's column frames) as all their learning positions: 10,486 PIPs;
  - (b) PIPs with a gap that only some of their learning positions have: 5,282 PIPs (none has a gap that no learning position has).
  - For each: PIPs in, agree, undecidable, no box, rejected, covered. The stop rule above applies to (b) as well; the split only describes the result and loosens nothing.
  - Audit PIPs (300): (a) 200 equal, 2 class two positions; (b) 98 equal. The 98 are above 60, but they were read before the anchor change, so they are not blind.
- Scripts for the report, written before any corpus-check output was read: gapsplit.py 6491d569 (writes tile/gapsplit.json); report2.py fc2e8663 gives the per-version, per-check counts by block column / not, every v3-rejected PIP on covt/ by name, the control and the gap split. chain.py 81760093 / chain_tile.py 0893ec68 give the chain from 15,880.
