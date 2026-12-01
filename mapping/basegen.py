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
  5. the I/O tiles: cells predicted from the class of one or two pad slots (bonded / unbonded / special / none, from
     ioeprobe.py; out/ioe.json), only the predicates without an error (IO_RULES)
  ... (further rules: the rest of the I/O tiles, periphery)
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
LAST_GEN = None
# per row of an M9K column, (frame from the column's first frame, row from the row anchor); found in every row of both
# columns of the all-zero baseline
M9K_PATTERN = [(0, -34), (1, -34), (1, -30), (1, -29), (3, -32), (3, -30), (3, -29), (4, -30), (5, -31), (6, -31),
               (6, -30), (6, -29), (7, -30), (11, -64), (11, -60), (11, -58), (11, -55), (11, -54), (11, -7), (11, -5),
               (11, -2), (11, -1), (12, -64), (13, -69), (13, -65), (13, -64), (13, -61), (13, -55), (13, -8), (13, -2)]
MULT_PATTERN = [(0, -33)]
SPINE_PATTERN = [(f, r) for f in (0, 1) for r in (-63, -52, -42, -29, -21, -9)]
SPINE_CTRL_ROWS = (7, 8, 21, 22)
# I/O tiles (rule 5): (side, cell offset, slot N or (and|or, N1, N2), slot classes): the cell is set when the slot's
# class (out/ioe.json, the baseline's own pins A..D "used") is in the set.  Offsets: left/right (frame from the I/O
# column's first frame 37 / 1966, row from the row anchor); bottom/top (frame from the LAB column's f0, line).  Only
# predicates without an error on the baseline are kept, with one slot class only (a natural group, not a mixture that
# fits 28-36 tiles by chance): classes from ioe.json, split for bonded pins by Intel's pin table (pinattr.py: b_cfg,
# b_vref, b_clk, b_p / b_n differential halves, b_x); "bonded" left = bonded slots without a located pin
# the first set (2026-11-29): slot classes only (bonded / unbonded / special / none / used), one or two slots
IO_RULES_SLOT = [
    ('L', (8, -52), 21, ('unbonded',)),
    ('L', (8, -17), 7, ('unbonded',)),
    ('L', (8, 0), 0, ('unbonded',)),
    ('L', (10, -45), ('or', 0, 14), (('unbonded',), ('bonded', 'unbonded'))),
    ('L', (10, -10), 0, ('bonded', 'unbonded')),
    ('L', (10, -9), 0, ('bonded', 'unbonded')),
    ('L', (11, -51), 21, ('unbonded',)),
    ('L', (11, -34), 14, ('unbonded',)),
    ('L', (11, -16), 7, ('unbonded',)),
    ('R', (25, -51), 21, ('unbonded',)),
    ('R', (25, -34), 14, ('unbonded',)),
    ('R', (25, -16), 7, ('unbonded',)),
    ('R', (26, -45), 21, ('bonded', 'unbonded')),
    ('R', (26, -10), 0, ('bonded', 'unbonded')),
    ('R', (26, -9), 0, ('bonded', 'unbonded')),
    ('R', (28, -52), 21, ('unbonded',)),
    ('R', (28, -35), 14, ('unbonded',)),
    ('R', (28, -17), 7, ('unbonded',)),
    ('R', (28, 0), 0, ('unbonded',)),
    ('B', (-12, 3), 14, ('used',)),
    ('B', (-12, 8), 0, ('used',)),
    ('B', (-11, 10), 14, ('used',)),
    ('B', (-11, 22), 14, ('used',)),
    ('B', (-10, 4), 28, ('unbonded',)),
    ('B', (-8, 3), 28, ('unbonded',)),
    ('B', (-7, 2), 14, ('used',)),
    ('B', (3, 3), 0, ('none',)),
    ('B', (4, 4), 21, ('unbonded',)),
    ('B', (6, 3), 21, ('unbonded',)),
    ('B', (10, 3), 0, ('bonded', 'unbonded', 'used')),
    ('T', (-13, 2011), 28, ('bonded',)),
    ('T', (3, 2012), 0, ('none',)),
    ('T', (4, 2011), 21, ('unbonded',)),
    ('T', (6, 2012), 21, ('unbonded',)),
    ('T', (10, 2012), 0, ('bonded', 'unbonded')),
]
IO_RULES = [
    ('L', (8, -52), 21, ('unbonded',)),
    ('L', (8, -17), 7, ('unbonded',)),
    ('L', (8, 0), 0, ('unbonded',)),
    ('L', (9, -55), 0, ('bonded',)),
    ('L', (9, -54), 0, ('bonded',)),
    ('L', (9, -43), 0, ('bonded',)),
    ('L', (9, -42), 0, ('bonded',)),
    ('L', (9, -31), 0, ('bonded',)),
    ('L', (9, -30), 0, ('bonded',)),
    ('L', (9, -19), 0, ('bonded',)),
    ('L', (9, -12), 0, ('bonded',)),
    ('L', (9, -8), 0, ('bonded',)),
    ('L', (9, -7), 0, ('bonded',)),
    ('L', (10, -60), 0, ('bonded',)),
    ('L', (10, -58), 0, ('bonded',)),
    ('L', (10, -46), 0, ('bonded',)),
    ('L', (10, -34), 0, ('bonded',)),
    ('L', (10, -33), 0, ('bonded',)),
    ('L', (10, -22), 0, ('bonded',)),
    ('L', (10, -13), 0, ('bonded',)),
    ('L', (11, -51), 21, ('unbonded',)),
    ('L', (11, -34), 14, ('unbonded',)),
    ('L', (11, -16), 7, ('unbonded',)),
    ('R', (25, -51), 21, ('unbonded',)),
    ('R', (25, -34), 14, ('unbonded',)),
    ('R', (25, -16), 7, ('unbonded',)),
    ('R', (26, -60), 0, ('bonded',)),
    ('R', (26, -58), 0, ('bonded',)),
    ('R', (26, -46), 0, ('bonded',)),
    ('R', (26, -34), 0, ('bonded',)),
    ('R', (26, -33), 0, ('bonded',)),
    ('R', (26, -22), 0, ('bonded',)),
    ('R', (26, -13), 0, ('bonded',)),
    ('R', (27, -55), 0, ('bonded',)),
    ('R', (27, -54), 0, ('bonded',)),
    ('R', (27, -43), 0, ('bonded',)),
    ('R', (27, -42), 0, ('bonded',)),
    ('R', (27, -31), 0, ('bonded',)),
    ('R', (27, -30), 0, ('bonded',)),
    ('R', (27, -19), 0, ('bonded',)),
    ('R', (27, -12), 0, ('bonded',)),
    ('R', (27, -8), 0, ('bonded',)),
    ('R', (27, -7), 0, ('bonded',)),
    ('R', (28, -52), 21, ('unbonded',)),
    ('R', (28, -35), 14, ('unbonded',)),
    ('R', (28, -17), 7, ('unbonded',)),
    ('R', (28, 0), 0, ('unbonded',)),
    ('B', (-23, 10), 14, ('b_vref',)),
    ('B', (-23, 15), 14, ('b_vref',)),
    ('B', (-23, 23), 14, ('b_vref',)),
    ('B', (-21, 10), 14, ('b_vref',)),
    ('B', (-21, 18), 14, ('b_vref',)),
    ('B', (-21, 23), 14, ('b_vref',)),
    ('B', (-13, 3), 0, ('bonded',)),
    ('B', (-12, 2), 0, ('bonded',)),
    ('B', (-12, 3), 7, ('used',)),
    ('B', (-12, 8), 0, ('used',)),
    ('B', (-11, 10), 7, ('used',)),
    ('B', (-11, 22), 7, ('used',)),
    ('B', (-10, 4), 28, ('unbonded',)),
    ('B', (-8, 2), 0, ('bonded',)),
    ('B', (-8, 3), 28, ('unbonded',)),
    ('B', (-7, 2), 7, ('used',)),
    ('B', (0, 3), 0, ('bonded',)),
    ('B', (1, 2), 0, ('bonded',)),
    ('B', (3, 3), 0, ('none',)),
    ('B', (4, 2), 0, ('bonded',)),
    ('B', (4, 4), 21, ('unbonded',)),
    ('B', (5, 2), 0, ('bonded',)),
    ('B', (6, 3), 21, ('unbonded',)),
    ('T', (-24, 2012), 0, ('bonded',)),
    ('T', (-13, 2012), 0, ('bonded',)),
    ('T', (-12, 2013), 0, ('bonded',)),
    ('T', (-8, 2013), 0, ('bonded',)),
    ('T', (0, 2012), 0, ('bonded',)),
    ('T', (1, 2013), 0, ('bonded',)),
    ('T', (3, 2012), 0, ('none',)),
    ('T', (4, 2011), 21, ('unbonded',)),
    ('T', (4, 2013), 0, ('bonded',)),
    ('T', (5, 2013), 0, ('bonded',)),
    ('T', (6, 2012), 21, ('unbonded',)),
]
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
    import json
    ioe = json.load(open(os.path.join(OUT, "ioe.json")))
    used = {(1, 0, 0), (3, 0, 28), (3, 0, 14), (3, 0, 7)}
    pa = json.load(open(os.path.join(OUT, "pinattr.json")))

    def cls(x, y, n):
        k = f"X{x}_Y{y}_N{n}"
        if (x, y, n) in used:
            return "used"
        c = ioe.get(k, "none").split(":")[0]
        a = pa.get(k)
        if c == "bonded" and a:
            return "b_cfg" if a["cfg"] else "b_vref" if a["vref"] else "b_clk" if a["clk"] else "b_" + (a["diff"] or "x")
        return c
    labcols = sorted({x for (x, _y), _f, _l in L})
    add = set()
    def cls_slot(x, y, n):
        return "used" if (x, y, n) in used else ioe.get(f"X{x}_Y{y}_N{n}", "none").split(":")[0]
    for rules, cl in ((IO_RULES_SLOT, cls_slot), (IO_RULES, cls)):
      for sd, k, n, S in rules:
          if sd in "LR":
              tl = [((0 if sd == "L" else 41, y, None), (37 if sd == "L" else 1966) + k[0], anc[y] + k[1]) for y in anc]
          else:
              tl = [((x, 0 if sd == "B" else 29, None), col[x] + k[0], k[1]) for x in labcols]
          for (x, y, _), f, line in tl:
              if isinstance(n, tuple):
                  v1, v2 = cl(x, y, n[1]) in S[0], cl(x, y, n[2]) in S[1]
                  on = (v1 and v2) if n[0] == "and" else (v1 or v2)
              else:
                  on = n == "always" or cl(x, y, n) in S
              if on and (c := G.cell_of(f, line)):
                  add.add(c)
    print(f"rule 5, I/O tiles ({len(IO_RULES_SLOT)} + {len(IO_RULES)} predicates): right {len(add & truth)}, extra {len(add - truth)}")
    gen |= add
    global LAST_GEN
    LAST_GEN = gen                                      # for other scripts (zqprobe.py)
    print(f"rules 1-5: right {len(gen & truth)}, missed {len(truth - gen)}, extra {len(gen - truth)} of {len(truth)}"
          f" core cells ({100 * len(gen & truth) / len(truth):.1f}%)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
