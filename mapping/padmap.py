#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Package pin -> I/O element (IOPAD X, Y, N), from Quartus's timing report of the iopin: builds (routes.py; the
path's first hop after the pin), for the baseline's I/O rule (basegen.py, M7): which pad slots of which I/O tiles are
bonded.  Only the derived location per pin is kept.

  padmap.py [NPAR]            -> out/padmap.json {"PIN_A2": [x, y, n], ...}
"""
from __future__ import annotations

import concurrent.futures as cf
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # the repo root
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping", "hwtests")]
import routes  # noqa: E402
import xdev  # noqa: E402

OUT = os.path.join(HERE, "out")
PAD = re.compile(r"IOPAD_X(\d+)_Y(\d+)_N(\d+)$")


def one(pin: str):
    try:
        r = routes.route(xdev.Job("c10_016", f"iopin:{pin}:0", (10, 10, 0)), inputs="A")
    except SystemExit as e:
        return pin, None, str(e)[:120]
    for loc, _el, _ty in (r or {}).get("paths", {}).get("A", []):
        m = PAD.match(loc)
        if m:
            return pin, [int(m[1]), int(m[2]), int(m[3])], None
    return pin, None, "no IOPAD in the path"


def main() -> int:
    npar = int(sys.argv[1]) if len(sys.argv) > 1 else 8
    pins = json.load(open(os.path.join(OUT, "iopin_legal.json")))
    p = os.path.join(OUT, "padmap.json")
    res = json.load(open(p)) if os.path.exists(p) else {}
    todo = [q for q in pins if q not in res]
    with cf.ThreadPoolExecutor(npar) as ex:
        for pin, loc, err in ex.map(one, todo):
            if loc:
                res[pin] = loc
            else:
                print(pin, err, flush=True)
            json.dump(res, open(p, "w"), indent=0)
    print(f"{len(res)} of {len(pins)} pins located -> out/padmap.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
