#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Export the main flow's M9K contents layout for Kepler's independent check (#106, checks/m9k106 C1).

One JSON line per (site, layout): {"site": "X13_Y4", "layout": [width, depth], "cells": [[frame, byte, plane], ...]}
with cells in logical order: address-major, bit-minor (index = addr * width + bit), exactly as lib/m9kpatch.cell()
places them. 56 sites (X13 and X25, Y1..Y28) x the 7 layouts of m9kpatch.LAYOUTS. Our model only, no Quartus content.

  m9klayout_export.py OUT.jsonl.gz
"""
from __future__ import annotations

import gzip
import json
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping", "hwtests")]
import m9kpatch  # noqa: E402


def main() -> int:
    out = sys.argv[1]
    n = 0
    with gzip.open(out, "wt") as f:
        for x in (13, 25):
            for y in range(1, 29):
                site = f"X{x}_Y{y}"
                for (w, d) in sorted(m9kpatch.LAYOUTS):
                    cells = [list(m9kpatch.cell(site, a, b, (w, d))) for a in range(d) for b in range(w)]
                    f.write(json.dumps({"site": site, "layout": [w, d], "cells": cells}, separators=(",", ":")) + "\n")
                    n += 1
    print(f"{n} (site, layout) lines -> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
