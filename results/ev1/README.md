# ev1: validation of the edge C4 entry (#74), benny, 31 Dec

**Setup:** worktree at cf46e53, own nextpnr copy. Flags C10LP_GOALD=1 C10LP_ENTRY74=1, C10LP_PREFER = all 24,365 entry hops. Tables 3789295c48ed365c. `run.sh` is the driver.
- Timing round: 20/20 certified, equivalent and bit-identical (186 s).
- Batch b1 stopped at 03:34 on a false certificate: rd270156.
- Before the stop: 138 + 79 designs; every other certified design was bit-identical.

**rd270156** (`false_certificate_rd270156.json`; counts only, no bits):
- One real core cell differs (besides the RCF-mode bit): ours 1, Quartus 0.
- It is in the code of the edge-entry hop C4_X17_Y1_I54 -> C4_X17_Y0_I27.
- All 30 corpus uses of that hop also took the onward hop C4_X17_Y0_I27 -> R4_X14_Y1_I21. The cell is set in all 2,121 builds with that onward hop (any source) and in 0 of 3,665 builds where another source drives the line without it.
- rd270156 doesn't use the onward hop.
- The rebuild with the same settings is identical (same rbf, Quartus file and route).
