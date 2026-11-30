#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""M8: M4K_BUFFER -> R4 / C4 (the M9K's data outputs onto the fabric), from the m9kcorpus.py builds.  The selecting
cells sit in the west LAB column's driver frames: a pair (f0 + 13, r), (f0 + 15, r) of the LAB at the site's row,
the row r (from the site's row anchor) depending on the hop (rom design check: M4K_BUFFER I0 -> R4 I22 at X25: rows
-10; I1 -> R4 I24: -49); eastward R4s and the west C4s are selected in other frames.  Per hop key the cells set in
every build using it (at least 3), not in every M9K build, and in under half of the others: kept with 1-2 cells, as
[region, frame, row]: "W" frames from the west LAB column's f0 (X12 for X13 sites, X24 for X25: the M9K columns sit
at different distances from them), "M" from the M9K column's first frame.

  m9kdrv.py        -> out/m9k_drv.json {"column|y mod 4|k|type|idx|dx|dy": [[df, r], ...]}  (per M9K column and row
                    phase: wire indices rotate with the row; R4 I33 from buffer 1 at X13 only at y = 1 mod 4)
"""
from __future__ import annotations

import collections
import glob
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # the repo root
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping")]
import basegen as B  # noqa: E402
import routegraph as G  # noqa: E402
import routemap as R  # noqa: E402
import xdev  # noqa: E402

OUT = os.path.join(HERE, "out")
N = re.compile(r"(\w+?)_X(\d+)_Y(\d+)_N0_I(\d+)$")


def main() -> int:
    anc = {y: l0 for (_x, y), _f, l0 in B.labs()}
    base = open(os.path.join(OUT, "lo_quartus_0000.rbf"), "rb").read()
    bit = lambda b, c: b[32 + c[0] * 255 + c[1]] >> c[2] & 1  # noqa: E731
    uses = collections.defaultdict(list)
    allb = []
    for f in glob.glob(os.path.join(OUT, "c10_016__romx*-*.rcfroutes.json")):
        name = os.path.basename(f)[:-len(".rcfroutes.json")]
        buf = xdev.load(OUT, name)
        if buf is None:
            continue
        sx, sy = map(int, re.search(r"-X(\d+)_Y(\d+)-", name).groups())
        wf = R._col_frame(sx - 1)
        mf = R._col_frame(sx + 1) - 300                    # the M9K column's first frame
        # the west LAB column's frames ("W", from its f0) and the M9K column's own ("M", from its first frame,
        # outside the contents 14..269): eastward R4s and the west C4s are selected elsewhere than westward R4s
        on = {("W", df, r) for df in range(0, 23) for r in range(-69, 1)
              if (c := G.cell_of(wf + df, anc[sy] + r)) and bit(buf, c) and not bit(base, c)}
        on |= {("M", df, r) for df in [*range(-14, 14), *range(270, 283)] for r in range(-69, 1)
               if (c := G.cell_of(mf + df, anc[sy] + r)) and bit(buf, c) and not bit(base, c)}
        allb.append(on)
        for bl in json.load(open(f))["nets"].values():
            for b in bl:
                p = b["path"]
                if len(p) > 1 and p[0].startswith("M4K_BUFFER"):
                    mv = N.match(p[1])
                    k = f"{sx}|{sy % 4}|{p[0].rsplit('_I', 1)[1]}|{mv[1]}|{int(mv[4])}|{int(mv[2]) - sx}|{int(mv[3]) - sy}"
                    uses[k].append(on)
    model, st = {}, collections.Counter()
    common = set.intersection(*allb)                     # ROM mode, the reader's and counter's usual cells
    nb = len(allb)
    freq = collections.Counter(c for o in allb for c in o)
    for k, lst in uses.items():
        if len(lst) < 3:
            st["< 3 uses"] += 1
            continue
        # cells in every build using the hop, not in every build, and rare without it (lift): the select
        com = set.intersection(*lst) - common
        sel = sorted(c for c in com if (freq[c] - len(lst)) / max(nb - len(lst), 1) < 0.5)
        if 1 <= len(sel) <= 2:
            model[k] = [list(c) for c in sel]
            st[f"{len(sel)} cells"] += 1
        else:
            st[f"{min(len(sel), 5)} cells, not kept"] += 1
    json.dump(model, open(os.path.join(OUT, "m9k_drv.json"), "w"), indent=0)
    print(f"{len(uses)} M4K_BUFFER hop keys: {dict(st)} -> out/m9k_drv.json")
    for k in sorted(model)[:12]:
        print(" ", k, model[k])
    return 0


if __name__ == "__main__":
    sys.exit(main())
