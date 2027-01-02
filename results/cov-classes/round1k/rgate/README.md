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

## Results
To follow, after the round's tile v3.
