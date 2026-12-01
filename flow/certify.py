#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Certify or refuse a routed design without Quartus: is every hop priced from strong evidence?

Every hop of our route (out/ypnr_TOP.rcf) is priced by lib/switchmodel.py, which records the source (Model.why):
  strong  fix (a correction proved by a Quartus cross-check), solveN (the exact per-position solve, N builds), r4r4,
          r4drv, r4drv_right, lfb, neighbour (die-wide rules), c4drv, c4sel, corner (learnt key tables with strict
          evidence), tableN with N >= TABLE_MIN or 99 (oracle-measured)
  weak    long (the long-wire fallback), ...+shift (an ad-hoc frame shift), tableN with a small N, an unpriced
          routing hop, and hops into or out of an M9K or a multiplier (their taps are graded separately; not yet)
Hops priced by other code are not graded here: the clock tree (GLOBAL_CLK ... BLK_CLK_BUF) and LAB control
(LOCAL_INTERCONNECT -> LAB_CONTROL_MUX) are die-wide rules; an I/O block's input mux (the D5 output path) comes from
the pin path library.
A design is certified when no hop is weak.  The claim to test: a certified design is exact against Quartus's forced
build.  Exit 0 if certified.

  certify.py TOP          (after nextpnr/npnr_io.py; reads out/ypnr_TOP.rcf)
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
STRONG = {"fix", "r4r4", "r4drv", "r4drv_right", "lfb", "neighbour", "c4drv", "c4sel", "corner"}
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
    m = re.fullmatch(r"table(\d+)", tag)
    return bool(m) and int(m[1]) >= TABLE_MIN


def grade(top: str, m: S.Model | None = None) -> dict:
    """{"certified": bool, "weak": [(u, v, tag)], "tags": Counter, "hops": {(u, v): tag}}"""
    m = m or S.Model()
    rcf = open(os.path.join(HERE, "out", f"ypnr_{top}.rcf")).read()
    hops = {}
    for _s, bl in F.branches(rcf).items():
        for p, _d in bl:
            for u, v in zip(p, p[1:]):
                hops[(u, v)] = None
    weak, tags = [], collections.Counter()
    for (u, v) in hops:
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
        hops[(u, v)] = tag
        tags[re.sub(r"\d+$", "", str(tag))] += 1
        if not strong(tag):
            weak.append((u, v, tag))
    return {"certified": not weak, "weak": weak, "tags": tags, "hops": hops}


def main() -> int:
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    g = grade(sys.argv[1])
    import json
    json.dump({"certified": g["certified"], "hops": {f"{u}->{v}": t for (u, v), t in g["hops"].items()}},
              open(os.path.join(HERE, "out", f"certify_{sys.argv[1]}.json"), "w"))
    print(f"hops: {dict(g['tags'])}")
    for u, v, t in g["weak"][:20]:
        print(f"  weak: {u} -> {v} ({t})")
    print("certified: every hop from strong evidence" if g["certified"] else
          f"NOT certified: {len(g['weak'])} weak hops (run the Quartus cross-check, or don't rely on this file)")
    return 0 if g["certified"] else 1


if __name__ == "__main__":
    sys.exit(main())
