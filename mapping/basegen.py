#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Generate the all-zero baseline from models (long-term goal, user 2026-11-25): no Quartus compile.

Built up rule by rule and checked against Quartus's build (out/lo_quartus_0000.rbf, from make baseline) after each:
  1. every LAB: the cells set relative to its LE N0 in nearly every LAB of the baseline (LAB_PATTERN)
  2. the M9K columns (X13, X25): one per-row pattern, the same in both, from frame f0(next LAB column) - 300 and the
     row anchor (LE N0's row of the LABs on that row; it depends on y only)
  3. the multiplier columns (X18, X34): one cell per row, frame f0(next LAB column) - 28
  4. two spine frame pairs (X12's east side from f0(X12) + 17, X30's west side from f0(X30) - 22): 6 cells per frame
     and row; on rows 7, 8, 21, 22 (the clock control rows) also 11 cells in the frame before the pair
  ... (further rules: the I/O columns, periphery)
Reports, per rule, the core cells it gets right / misses / adds.

  basegen.py
"""
from __future__ import annotations

import collections
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # the repo root
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping")]
import lutpos  # noqa: E402
import rbfgeom  # noqa: E402
import routegraph as G  # noqa: E402
import routemap as R  # noqa: E402

OUT = os.path.join(HERE, "out")
# per row of an M9K column, (frame from the column's first frame, row from the row anchor); found in every row of both
# columns of the all-zero baseline
M9K_PATTERN = [(0, -34), (1, -34), (1, -30), (1, -29), (3, -32), (3, -30), (3, -29), (4, -30), (5, -31), (6, -31),
               (6, -30), (6, -29), (7, -30), (11, -64), (11, -60), (11, -58), (11, -55), (11, -54), (11, -7), (11, -5),
               (11, -2), (11, -1), (12, -64), (13, -69), (13, -65), (13, -64), (13, -61), (13, -55), (13, -8), (13, -2)]
MULT_PATTERN = [(0, -33)]
SPINE_PATTERN = [(f, r) for f in (0, 1) for r in (-63, -52, -42, -29, -21, -9)]
SPINE_CTRL_ROWS = (7, 8, 21, 22)
SPINE_CTRL_PATTERN = [(-1, r) for r in (-62, -56, -50, -45, -40, -34, -28, -22, -16, -10, -5)]


def labs():
    for x in range(42):
        if R._col_frame(x) is None:
            continue
        for y in range(1, 29):
            try:
                c0 = lutpos._predict_phys(x, y, 0)
            except (ValueError, KeyError):
                continue
            yield (x, y), min(c[0] for c in c0), min(c[1] for c in c0) + lutpos.PLANE_START[c0[0][2]]


def core_cells(buf, g):
    crc = {32 + f * 255 + 255 - k for f in g.crc_frames for k in (1, 2)}
    return {((i - 32) // 255, (i - 32) % 255, b) for i in range(32 + 37 * 255, len(buf)) if i not in crc
            for b in range(8) if buf[i] >> b & 1}


def main() -> int:
    z = open(os.path.join(OUT, "lo_quartus_0000.rbf"), "rb").read()
    g = rbfgeom.infer(z)
    truth = core_cells(z, g)
    L = list(labs())
    cnt = collections.Counter()
    for _xy, f0, l0 in L:
        for f in range(-24, 11):                     # one LAB's own frames and rows (-25 = the west LAB's +10,
            for r in range(-69, 1):                  # row -70 = the LAB below's row 0)
                c = G.cell_of(f0 + f, l0 + r)
                if c and c in truth:
                    cnt[(f, r)] += 1
    pattern = sorted(k for k, n in cnt.items() if n >= 0.5 * len(L))
    gen = set()
    for _xy, f0, l0 in L:
        gen |= {G.cell_of(f0 + f, l0 + r) for f, r in pattern}
    gen.discard(None)
    print(f"rule 1, LAB pattern ({len(pattern)} cells x {len(L)} LABs): right {len(gen & truth)}, missed "
          f"{len(truth - gen)}, extra {len(gen - truth)} of {len(truth)} core cells")
    # where the pattern is wrong: per LAB, cells missing / extra
    bad = collections.Counter()
    for (x, y), f0, l0 in L:
        mine = {G.cell_of(f0 + f, l0 + r) for f, r in pattern}
        miss = len(mine - truth)
        if miss:
            bad[(x, y)] = miss
    print("  LABs where pattern cells are clear in the baseline:", len(bad), sorted(bad.items())[:20])
    print("  pattern:", pattern)
    anc = {}
    for (_x, y), _f0, l0 in L:
        anc[y] = l0
    col = {x: R._col_frame(x) for x in range(42)}
    for name, starts, pat in (("rule 2, M9K columns", (col[14] - 300, col[26] - 300), M9K_PATTERN),
                              ("rule 3, multiplier columns", (col[19] - 28, col[35] - 28), MULT_PATTERN)):
        add = {G.cell_of(a + f, l0 + r) for a in starts for l0 in anc.values() for f, r in pat} - {None}
        print(f"{name} ({len(pat)} cells x {len(anc)} rows x {len(starts)}): right {len(add & truth)}, extra "
              f"{len(add - truth)}")
        gen |= add
    starts = (col[12] + 17, col[30] - 22)
    add = {G.cell_of(a + f, l0 + r) for a in starts for l0 in anc.values() for f, r in SPINE_PATTERN}
    add |= {G.cell_of(a + f, anc[y] + r) for a in starts for y in SPINE_CTRL_ROWS for f, r in SPINE_CTRL_PATTERN}
    add.discard(None)
    print(f"rule 4, spine frames: right {len(add & truth)}, extra {len(add - truth)}")
    gen |= add
    print(f"rules 1-4: right {len(gen & truth)}, missed {len(truth - gen)}, extra {len(gen - truth)} of {len(truth)}"
          f" core cells ({100 * len(gen & truth) / len(truth):.1f}%)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
