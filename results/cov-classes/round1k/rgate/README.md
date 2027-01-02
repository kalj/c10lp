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

## Results
To follow, after the round's tile v3.
