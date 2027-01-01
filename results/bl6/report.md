# bl6: BACKLOG item 3, #69 Part B ownership tie on 120 builds (benny, 1 Jan 2027)

Fresh worktree `c10lp-bl6` at master `74d15528` (copy.txt inputs). Main index via `C10LP_INDEX` (read-only). owntie.py's sample
(`Random(69)` over the sorted main corpus, 120 builds) copied with route.json into `out/fuzz_corpus` (no links), so owntie takes
all 120 (same set). Solved keys for `C10LP_OWN_SOLVED`: results/r3-226/classsolve_accepted_sib226.json.gz unpacked (bl3 skipped this
item because the local r3-226 file was gone). `C10LP_GOALD=1`; sdecode build, then the `C10LP_OWN=1` build; owntie under
`ulimit -v 32000000` + `timeout 4800`. r3-249 (60 builds, 9dbb664) for comparison: results/r3-249.

**Done**: owntie rc=0, 13 min (total 19 min), peak RSS 0.0 GB, MemAvailable min 34 GB.

```
602693 strict switches (602186 LAB pips, 507 more from pin paths) -> /home/kalle/claude-c10lp-workdir/c10lp-bl6/out/strict_switches_goald.json
  + 264552 observed hops with a solved code (/home/kalle/claude-c10lp-workdir/bl6-run/classsolve_accepted_sib226.json)
935496 strict switches (670317 LAB pips, 265179 more from pin paths) -> /home/kalle/claude-c10lp-workdir/c10lp-bl6/out/own_switches_goald.json
120 builds decoded; 10672 distinct unknown cells next to coded hops only
{'not tied to a coded hop': 10288, 'partly with a coded hop': 108, 'tied, hop not certified': 16, 'too few builds': 258, 'tied, hop certified': 2}
  certified: R4_X11_Y1_N0_I24->R4_X7_Y1_N0_I24 [280, 69] [3225, 3225, 3305]
  certified: R4_X11_Y1_N0_I24->R4_X7_Y1_N0_I24 [283, 68] [3225, 3225, 3305]
```

## The two certified ties (hop R4_X11_Y1_N0_I24->R4_X7_Y1_N0_I24), checked on the full index (161,911 builds, 1 Jan 09:25)

- The hop is used in 3,305 builds; both cells are set in 3,225, every one of them with the hop; never one cell alone, never without the hop.
- The 3,225 are exactly the builds that continue with the next hop R4_X7_Y1_N0_I24->C4_X6_Y0_N0_I21 (3,225 of 3,225); the 80 builds
  that use the hop without that next hop have both cells clear (80 of 80). The next hop never occurs without the hop in the index
  (the wire R4_X7_Y1_N0_I24 has 6 other drivers, 640 uses, none continuing to C4_X6_Y0_N0_I21).
- So the cells are not in the hop's code (clear in 80 uses of it); they go with the next hop, whose multiplexer is at X7 where the
  cells are (Tycho: the hop's own code is at X11). The next hop is not certified ("not measured"), so no certified switch uses them.
- owntie looks near the named position of the target wire; for a leftward R4 that is the far end, so a tie there can belong to the
  next hop out of that wire, not to the hop into it.
- Scripts: `cohops.py`, `nexthop.py` (counts and hop names only).
