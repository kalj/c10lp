#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Per I/O slot attributes from Intel's published pin table (data/10cl016_pinout.xls, the U256 sheet; public
documentation, approved for this use 2026-12-01; the file itself is not committed): for the slots whose pin padmap.py
located, the bank, whether the pin is its bank's VREF, the differential pair half (DIFFIO p / n), a clock role
(DPCLK / CDPCLK) and a configuration role.  Only these derived attributes are kept.

  pinattr.py CSV          (the U256 sheet as CSV: soffice --convert-to csv)  -> out/pinattr.json {"X0_Y3_N0": {...}}
"""
from __future__ import annotations

import csv
import json
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # the repo root
OUT = os.path.join(HERE, "out")


def main() -> int:
    rows = list(csv.reader(open(sys.argv[1], encoding="utf-8", errors="replace")))
    hdr = next(i for i, r in enumerate(rows) if r and r[0] == "Bank Number")
    pins = {}
    for r in rows[hdr + 1:]:
        if len(r) < 7 or not r[6].strip():
            continue
        bank, vref, name, opt, cfg, diff, ball = (x.strip() for x in r[:7])
        pins[f"PIN_{ball}"] = dict(bank=bank, vref=opt.startswith("VREF"), func=name,
                                   diff=(diff[-1] if diff.startswith("DIFFIO") else ""),
                                   clk=("cdpclk" if "CDPCLK" in opt else "dpclk" if "DPCLK" in opt else
                                        "clk" if name.startswith("CLK") else ""),
                                   cfg=bool(cfg))
    pm = json.load(open(os.path.join(OUT, "padmap.json")))
    out = {f"X{x}_Y{y}_N{n}": dict(pins[p], pin=p) for p, (x, y, n) in pm.items() if p in pins}
    json.dump(out, open(os.path.join(OUT, "pinattr.json"), "w"), indent=0)
    import collections
    print(f"{len(pins)} U256 pins, {len(out)} located slots;",
          {k: dict(collections.Counter(str(v[k]) for v in out.values())) for k in ("vref", "diff", "clk", "cfg")})
    return 0


if __name__ == "__main__":
    sys.exit(main())
