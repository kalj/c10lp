# zero_own refusals: test cases for widening the #43 exemption (Tycho 31 Dec)
**What happened:** the decoder (`sdecode.required_missing`) refused these builds. They had a design LUT placed in X10Y10 LE0 / LE1, the empty design's own D5 driver LE. That LE's cells are in `out/zero_own_bits.json`, so they are required to be 0, but here they are set by the design's own LE.
- The #43 exemption covers only the LUT-input-select ("lutin") cells of decoded LEs.
- It doesn't cover the LE's other cells, such as its "used" cell (400,222,5) = frame g0−1 at LE0's byte 222 (LE0's LUT is at frames 401–408, bytes 222/223, plane 5).
- No routed hop's code holds any of these cells. The decoder is right to fail closed; its exemption is too narrow, and no bit is wrong.

**The 10 cases** (`cases.json`): builds whose table fingerprint at build time equals their worktree's fingerprint today, so they decode now as they did then. Each entry gives the design, worktree and commit, batch, region, tables fingerprint, and the exact required-0-but-set cells. No netlists or bitstreams. The refused files stay on benny (`<worktree>/out/sv/<batch>/ypnr_<design>.rbf.refused`).

**Context:** of the 122 kept refused files, 107 decode today. Of those, 57 have zero_own cells set that no strict-table code explains.
- 47 of the 57 have changed tables since the build and were left out.
- All 57 include (400,222,5); 54 have only cells in X10Y10 LE0/LE1's area.
- 11 other files fit rd280399's pattern: a zero_own cell set by a switch the design really routes. Switches: R4_X4_Y10_I15 -> R4_X7_Y10_I12 (11 cells), R4_X6_Y10_I18 -> C4_X6_Y6_I12 (2), R4_X8_Y6_I26 -> C4_X9_Y7_I7 (1).
