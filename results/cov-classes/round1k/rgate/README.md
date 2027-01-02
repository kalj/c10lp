# Records for the proposed reuse rule (mapping/reusegate.py), from the round of 1,000 (Tycho 2 Jan ~15:20)

The filter is mapping/reusegate.py on research/84-reuse-rule (1575c08, sha256 ef224d21e2b3a393). Nothing uses it, and no certificate comes from it. The records stay on benny; only the scripts, their hashes and counts are here.

## Scripts, fixed before any v3 output of the round is read (2 Jan, pushed 15:25)
- records.py (sha256 3db07595078fe82c): the round's results (tile version, analyse_tile.py 080f7355; v3 = cconf3.py 01da54bf on covt/) -> RECORDS, one per pool PIP (15,880 = 15,768 in the 993 measured classes + 112 in the 7 two-position classes):
  - kind, class, both ends' positions;
  - one entry per position of the class (3, or the 5 of the 2 reuse-measured keys): a digest of the answer's bits relative to the tile anchor; runs = 2 only if answered in both runs and equal, 1 if answered in one run, 0 if unanswered or the runs differ; the open flag (a run flagged it and its xref doesn't refute it);
  - v3's verdict ("no corpus build" / "not checked" where cconf3 has none), and per corpus build the source wire's driver and the target wire's continuations (one index hop array = one build, as chain_tile.py);
  - whether a PIP certified on master 1895d23 leads into the target wire.
- rcompare.py (sha256 553ada82d3ffa11f): reusegate.refuse() per record vs chain_tile.py's v3 chain on 1895d23 (key not measured -> hole -> fewer than 2 corpus builds -> no certified PIP into v -> v3 verdict -> covered), crossed by reason. Also what the two-runs rule costs (refuse() with one-run answers counted as two) and the filter's build rule vs chain_tile's stricter count on covered PIPs.
- A PIP where the two disagree without an explanation is a finding.

## New record format (57c227d, 2 Jan 15:27): records.py and rcompare.py replaced before they were run
Tycho: reusegate.py changed to 57c227d (sha256 c1dc56194ccce667): kind and place from the PIP's name, each measured position by its PIP name, gap per PIP and per position, other_shape (Kepler's shape key, checks/84), builds as {build, driver, on} with two different drivers required, any measured position under 2 runs refuses, and the filter reads the held, refused and guarded PIPs from the repository itself.
- records2.py (sha256 a2f50fe82fb98713): as records.py in the new format. gap = gapsplit.py's (frame of vanchor(C4's X, R4's Y) minus frame of vanchor(R4's X, R4's Y)); other_shape from checks/shape84/shape.py (525d5f33, copied unchanged, sha256 6e6101a515d7fb45) with Geo on master 1895d23's out/goald_exists.json: true if the PIP's shape key is none of its class's measured positions' keys; left out where a key can't be computed; build = the index's build name; driver None unless the build has exactly one.
- rcompare2.py (sha256 c8f8de5f2f03c508): as rcompare.py against 57c227d's refuse(pip, record, held_lists()); also the groups of the qualifying PIPs, and why covered PIPs fail the new build rule.
- Both fixed before any v3 output of the round is read; they run after the round's tile v3.

## Held lists on the round's pool (heldcount.py sha256 1589f2cecf6ae43d, names only; 57c227d's out/ and docs/goal_d/)
- Of the 15,880 pool PIPs: in assoc_hold.json 0, d1_excluded.json 0, hopfix.json refused 3, e56_cut 0; touching one of the 237 guarded wires 4. Removed by any of them 7, left 15,873. (The pool was drawn from PIPs that aren't certified and aren't in earlier entries, which keeps held PIPs out of it.)
- assoc_hold.json, all 95,599 held PIPs by the recorded reason:
  - lack of evidence 92,679: no cell recorded (not measured, reading failed, or the rim deferral of 29 Dec) 92,375; text "precaution" at a hole-edge position, probe pending 161; "precaution", same shape as six switches Quartus refused, never seen used 91; R24 / C16 pin-path switch never in a Quartus-identical design 52.
  - a probe or check spoke against them 2,920: assoc.py cell(s) recorded (a cell set with the PIP in every corpus build, not explained; confirmed or not yet measured) 2,677; class key contradicted (#71 point 0, r3-226) 127; refused by Quartus in forced builds (#72 and RCF errors) 52; corpus check flags a cell owned by no code (#71, r3-242 / r3-244) 24; code outside its mux block (muxcheck) 22; shares a cell with the baseline's own D5 driver (#109) 12; only in the router's graph (#74) 5; a cell no code owns (#69 part B) 1.
  - held_class_keys (12 class keys) is not read by reusegate.py.

## Filter at fa7c103 (Kepler's second review; Tycho 2 Jan ~15:38), pushed 15:41
c10lp-rgate moved to fa7c103 (reusegate.py sha256 52b45e5513881e38) before the records run. Same record format; stricter content (full wire names, "on" a list, a build name once per PIP, two drivers and two continuations, every measured position itself placed, not held, not on a guarded wire; held class keys).
- records2.py already gives full names, lists and one entry per build; a build without exactly one driver gets driver None, which fa7c103 refuses.
- rcompare3.py (sha256 cf9b5c2e8f005d60) replaces rcompare2.py (never run): the same comparison against fa7c103, plus the PIPs and classes lost only to the rule on measured positions (refuse() with that one test switched off for the positions), how many of those classes offer another position that passes, and records with a build name twice.
- Held class keys: out/assoc_hold.json "held_class_keys" (12 keys) are written as classsolve.key_of joined with "|", the same format as the round's class keys (certify.py stops if one matches no class). None of the 12 is a round class.

## Results (2 Jan 15:42-15:55)
Records: records2.py run 15:41-15:42 (95 s, 11.3 GB), RECORDS sha256 e5576b676d182fc7 (local). records3.py (sha256 7f47fc728692113a; Tycho 15:48): driver null only where the index has no hop into the source wire, "ERROR: n hops" for 2 or more. It found 0 builds with 2 or more, so its output is byte-identical (same sha256).
- In 321,969 build entries (8,010 of the 15,880 PIPs have at least one) the source C4 wire has no hop into it in the index: the index stores LE_BUFFER / C4 / R4 -> C4 hops, not what drives these (no node type for it; likely I/O or memory-block outputs). 31,058 entries (1,853 PIPs) have no continuation of the target wire in the index.

| | fa7c103 | 3282fc0 (builds with driver null not counted) |
|---|---|---|
| QUALIFIES | 2,448 | 5,372 |
| class: a measured position at the hole or on a guarded wire | 6,878 | 6,878 |
| own position: too few independent builds | 4,184 | 1,260 |
| at the hole | 1,706 | 1,706 |
| class: fewer than 3 positions, or one not in two runs | 294 | 294 |
| own position: undecidable (companion) | 243 | 243 |
| own position: no box | 111 | 111 |
| own position: unexplained bit | 9 | 9 |
| a guarded wire | 4 | 4 |
| held, cut or refused before | 3 | 3 |

- Chain (chain_tile's v3 chain on 1895d23): COVERED 14,716; fewer than 2 corpus builds 508; v3 undecidable 292; no certified PIP into v 163; key two positions 112; hole 85; v3 unexplained bit 3; v3 predicted bit off 1.
- Every PIP the filter lets through is chain-covered (0 qualified and not covered, at both commits). Covered and not qualified at 3282fc0: 9,344, by the filter's reason: a measured position at the hole / guarded 6,243; at the hole (the filter's wider margin) 1,578; too few independent builds 1,260; fewer than 3 positions in two runs 260; held 3. Each reason is a rule the chain doesn't have; none is unexplained.
- Builds on the 14,716 covered PIPs (3282fc0): chain's stricter count 14,620, the filter's builds_enough 11,700 (0 that the filter accepts and the chain doesn't). Refused by builds_enough: 926 have a build with no continuation in the index (still refuses the PIP at 3282fc0), 257 have one driver only, 1,833 have too few builds left once the builds with driver null are skipped (rcompare3 labels these "a build without a single driver").
- Two-runs rule: 221 PIPs qualify only if one-run answers count (3282fc0; 131 at fa7c103), all chain-covered.
- Rule on measured positions: it refuses 6,878 PIPs in 457 classes (454 measured positions at the hole, 3 on a guarded wire). Lost only to it: 4,172 PIPs in 377 classes at 3282fc0 (2,356 in 351 at fa7c103). All 377 classes offer another position that passes: one more measurement each (377) would bring them back. Not built.
- Groups of the 5,372 qualifying PIPs: gap 3,580, shape 844, edge 461, two builds 61; in no group 865.
- rcompare3.log's first heading says "fa7c103" in both runs: the text is fixed in the script; the second run imported 3282fc0 (c10lp-rgate checked out at 3282fc0, reusegate.py sha256 8c6bc2c3fee9b196).
