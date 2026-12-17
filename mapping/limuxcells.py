#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The LE input-select cells chip-wide (#60): every cell the die-wide LUT-input select codes (out/limux_dw.json) can
set, at every LE of every LAB, as flow/asm.py lut_input places them.  Routing codes and these are disjoint (only 2 of
239,834 routed switches' model codes touch the set, both at X3-4 / Y0-3), so the residue and far-end readings leave
them out.  Derived from tracked tables; rebuilt when missing.

  limuxcells.py      -> out/limux_cells.json (a list of [frame, row])
"""
from __future__ import annotations

import json
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping")]
OUT = os.path.join(HERE, "out")


def build() -> str:
    import basegen as B
    import lutpos
    dw = json.load(open(os.path.join(OUT, "limux_dw.json")))
    codes = dw.get("codes", dw) if isinstance(dw, dict) and "codes" in dw else dw
    lim = set()
    for (x, y), _f, _l in B.labs():
        for n in range(0, 32, 2):
            try:
                c = lutpos._predict_phys(x, y, n)
            except (ValueError, KeyError):
                continue
            f0, lo, bit = lutpos.le_base(c)
            odd = (n // 2) % 2
            for k, e in codes.items():
                if not isinstance(e, list) or int(k.split("|")[3]) != odd:
                    continue
                for df, col in e:
                    lim.add((f0 + df, lo + (col - 2 if odd else col) + lutpos.PLANE_START[bit]))
    p = os.path.join(OUT, "limux_cells.json")
    json.dump(sorted(lim), open(p, "w"))
    return p


def ensure() -> str:
    p = os.path.join(OUT, "limux_cells.json")
    return p if os.path.exists(p) else build()


if __name__ == "__main__":
    print(build(), flush=True)
