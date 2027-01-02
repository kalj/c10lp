# open978: forced-driver probes for the 978's open PIPs (2 Jan 2027)

For every us978 PIP whose driver test read "open: only one driver seen, and u has certified drivers", the source wire u was forced through its certified drivers (open135's method: pass 0 with the first certified driver, pass 1 with the second, or the same one if u has only one; 4 builds and 2 controls per pass). The #60 control was included in both batches. Master 1895d23 worktree, #56 routed file.

- Batch 1, the 36 of w1-w3 (open978.json): 36 clean, 0 needed, 0 open. 26 over u's only certified driver, 10 over both of 2.
- Batch 2, the 35 of o1-o3: 35 clean, 0 needed, 0 open. 22 over u's only certified driver, 13 over both of 2.
- Control: "needed" in both batches over both its certified drivers, 8 of 8 honoured builds with the far bit and the controls off, as it must.

So all 71 open PIPs of the 978 are clean: their far bits stay off when u is driven by a certified driver. Still to probe in the next batch: R4_X22_Y3_N0_I21->C4_X23_Y0_N0_I13, whose far bits are only "consistent" with its code-less driver (to force a second driver of its source wire), and o3's PIP with too few honoured builds.

records.json: per PIP, per batch, the verdict, honoured builds per certified driver, controls with the same driver and counts of far bits set or explained. Names and counts only.
