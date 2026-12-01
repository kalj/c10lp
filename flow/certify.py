#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Certify or refuse a routed design without Quartus: is every hop priced from strong evidence?

Every hop of our route (out/ypnr_TOP.rcf) is priced by lib/switchmodel.py, which records the source (Model.why):
  strong  solveN (the exact per-position solve, N builds), r4r4, r4drv, r4drv_right, lfb, neighbour (die-wide
          rules), c4drv, c4sel, corner (learnt key tables with strict evidence), tableN with N >= TABLE_MIN
  not on their own (wrong in the 30 bigger designs rd1600-1629, 2026-12-01): fix (a cross-check's correction: another
          design proved other cells for the same hop) and oracle / table99 (measured entries)
  weak    long (the long-wire fallback), ...+shift (an ad-hoc frame shift), tableN with a small N, an unpriced
          routing hop, and hops into or out of an M9K or a multiplier (their taps are graded separately; not yet)
Hops priced by other code are not graded here: the clock tree (GLOBAL_CLK ... BLK_CLK_BUF) and LAB control
(LOCAL_INTERCONNECT -> LAB_CONTROL_MUX) are die-wide rules; an I/O block's input mux (the D5 output path) comes from
the pin path library.
  plus: a hop of the pin path library (Quartus's own corpus routes, exact cells), and a hop in the ledger of verified
  hops (out/verified_hops.json: this node pair with these cells was in a design exact against Quartus's forced build
  where no other hop of that design shared a cell with it, which could hide an error)
A design is certified when no hop is weak.  The claim to test: a certified design is exact against Quartus's forced
build.  Exit 0 if certified.

  certify.py TOP            (after nextpnr/npnr_io.py; reads out/ypnr_TOP.rcf)
  certify.py --record TOP   (after an exact Quartus cross-check of TOP: add its hops to the ledger)
"""
from __future__ import annotations

import collections
import os
import re
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # the repo root
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping")]
import rcfforce as F  # noqa: E402
import switchmodel as S  # noqa: E402

TABLE_MIN = 5
STRONG = {"r4r4", "r4drv", "r4drv_right", "lfb", "neighbour", "c4drv", "c4sel", "corner"}
OTHER = {("GLOBAL_CLK_H", "GLOBAL_CLK_V"), ("GLOBAL_CLK_V", "SCLK_TO_ROWCLK_BUF"), ("SCLK_TO_ROWCLK_BUF", "LAB_CLK"),
         ("LAB_CLK", "BLK_CLK_BUF"), ("LOCAL_INTERCONNECT", "LAB_CONTROL_MUX")}
BLOCKS = ("DSP_BUFFER", "M4K_BUFFER", "BLOCK_INPUT_MUX", "DSP_", "M9K")


def kind(n: str) -> str:
    return re.sub(r"_X\d+.*", "", n)


def strong(tag: str | None) -> bool:
    if tag is None:
        return False
    if tag in STRONG or tag.startswith("solve"):
        return True
    m = re.fullmatch(r"table(\d+)", tag)                # 99: oracle-measured, wrong in 3 of 30 bigger designs
    return bool(m) and TABLE_MIN <= int(m[1]) < 99


LEDGER = os.path.join(HERE, "out", "verified_hops.json")


def verified(led: dict, u: str, v: str, cells) -> bool:
    e = led.get(f"{u}->{v}")
    return bool(e and cells is not None and sorted(map(list, cells)) == e["cells"]
                and e.get("alone") and not e.get("conflict"))
    # "alone" required (in some exact design no other hop shared a cell with it): two designs aren't enough; rd1608's
    # R4 -> C4 turn was verified in 3 designs, each with the C4's continuation setting 2 of its cells, and wrong alone


def record(top: str, path: str = LEDGER) -> int:
    """After a design came out exact against Quartus's forced build: add its priced hops to the ledger."""
    import json
    c = json.load(open(os.path.join(HERE, "out", f"certify_{top}.json")))
    led = json.load(open(path)) if os.path.exists(path) else {}
    cells = {h: [tuple(x) for x in cl] for h, cl in c["cells"].items() if cl}
    use = collections.Counter(x for cl in cells.values() for x in set(cl))
    n = 0
    for h, cl in cells.items():
        alone = all(use[x] == 1 for x in cl)
        e = led.get(h)
        if e and e["cells"] != sorted(map(list, cl)):
            e["conflict"] = True                     # other cells verified before: keep the first, mark it
            continue
        e = led.setdefault(h, {"cells": sorted(map(list, cl)), "designs": []})
        if top not in e["designs"]:
            e["designs"].append(top)
            n += 1
        e["alone"] = e.get("alone", False) or alone
    json.dump(led, open(path, "w"), separators=(",", ":"))
    return n


def grade(top: str, m: S.Model | None = None) -> dict:
    """{"certified": bool, "weak": [(u, v, tag)], "tags": Counter, "hops": {(u, v): tag}, "cells": {(u, v): bits}}"""
    import json
    m = m or S.Model()
    led = json.load(open(LEDGER)) if os.path.exists(LEDGER) else {}
    lib = json.load(open(os.path.join(HERE, "out", "iopaths.json")))
    libhops = {(a, b) for k in ("input", "output") for p in lib[k].values() for a, b in zip(p, p[1:])}
    rcf = open(os.path.join(HERE, "out", f"ypnr_{top}.rcf")).read()
    hops = {}
    for _s, bl in F.branches(rcf).items():
        for p, _d in bl:
            for u, v in zip(p, p[1:]):
                hops[(u, v)] = None
    weak, tags, cells = [], collections.Counter(), {}
    for (u, v) in hops:
        if (u, v) in libhops:
            hops[(u, v)] = "iolib"
            tags["iolib"] += 1
            continue
        io = re.search(r"_X(\d+)_Y(\d+)_", v)
        if (kind(u), kind(v)) in OTHER or (kind(v) == "BLOCK_INPUT_MUX" and io
                                            and (int(io[2]) in (0, 29) or int(io[1]) in (0, 41))):
            # the output pin's block input (an I/O block): the pin path library, Quartus's own corpus routes
            hops[(u, v)] = "other"
            tags["other"] += 1
            continue
        try:
            b = m.bits(u, v)
        except Exception:                                # noqa: BLE001  (a node outside the model)
            b = None
        tag = m.why.get((u, v)) if b is not None else None
        if any(x.startswith(BLOCKS) for x in (u, v)):
            tag = f"block:{tag}"
        cells[(u, v)] = b
        if not strong(tag) and verified(led, u, v, b):
            tag = f"verified:{tag}"
        hops[(u, v)] = tag
        tags[re.sub(r"\d+$", "", str(tag))] += 1
        if not (strong(tag) or str(tag).startswith("verified:")):
            weak.append((u, v, tag))
    return {"certified": not weak, "weak": weak, "tags": tags, "hops": hops, "cells": cells}


def main() -> int:
    if len(sys.argv) == 3 and sys.argv[1] == "--record":
        print(f"{record(sys.argv[2])} hops recorded as verified by {sys.argv[2]}")
        return 0
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    g = grade(sys.argv[1])
    import json
    json.dump({"certified": g["certified"], "hops": {f"{u}->{v}": t for (u, v), t in g["hops"].items()},
               "cells": {f"{u}->{v}": b for (u, v), b in g["cells"].items()}},
              open(os.path.join(HERE, "out", f"certify_{sys.argv[1]}.json"), "w"))
    print(f"hops: {dict(g['tags'])}")
    for u, v, t in g["weak"][:20]:
        print(f"  weak: {u} -> {v} ({t})")
    print("certified: every hop from strong evidence" if g["certified"] else
          f"NOT certified: {len(g['weak'])} weak hops (run the Quartus cross-check, or don't rely on this file)")
    return 0 if g["certified"] else 1


if __name__ == "__main__":
    sys.exit(main())
