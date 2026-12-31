#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#106, the M9K output entry (C10LP_ENTRY106, off by default; needs Karl's decision): the first switch of a block RAM's
data output, M4K_BUFFER -> R4 / C4 / local line, measured on ROM builds and checked on builds the measurement didn't see.
From benny's candidate file (results/m9kroutes/out_entry/entry_candidates_pooled.json.gz):

  entrym9k.py CANDIDATES.json.gz [--leave-out FINDINGS.json ...]   -> out/entry106_codes.json, out/entry106_keys.json, docs/goal_d/existence_m9kout.json.gz

The rules are the edge entry's (entryedge.why_not): >= 10 uses on each side, every cell set in all of them, a dual of 0,
the sweep passed, no far cell.  The far-cell search is pooled over the sites of a class: the ROM builds of one site are too
alike to tell a missing cell from a neighbour's, while a cell of the code must repeat at every site.  A class too small to
pool keeps the search at its own site.  Quartus's own routes in those builds are the evidence that the switch exists."""
import collections
import gzip
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping", "nextpnr")]
import entryedge as E  # noqa: E402

OUT = os.path.join(HERE, "out")
_HOP = re.compile(r"M4K_BUFFER_X(13|25)_Y\d+_N0_I\d+->(?:R4|C4|LOCAL_INTERCONNECT)_X\d+_Y\d+_N0_I\d+$")


def why_not(h: str, e: dict, model) -> str | None:
    if e.get("verdict") == "in" and not _HOP.match(h):
        return "not an M9K output switch"
    p = e.get("pooled far test") or {}
    if p.get("pooled"):
        if p.get("class sites", 0) < 3 or "surviving cells (relative)" not in p:
            return "pooled far search incomplete"
        far = p["surviving cells (relative)"]
    else:
        far = e.get("far cells (half B, per site)")
    e = {k: v for k, v in e.items() if not k.startswith("far cells")}
    if far is not None:
        e["far cells"] = far
    ex = e.get("existence") or {}
    if e.get("verdict") == "in" and min(ex.get("measurement builds routing it", 0), ex.get("holdout builds routing it", 0)) < 10:
        return "not shown to exist on both sides"
    return E.why_not(h, e, model, lambda _h: True)


def main() -> int:
    os.environ["C10LP_GOALD"], os.environ["C10LP_ENTRY106"] = "1", "0"
    import switchmodel as S
    m, take, left = S.Model(), {}, collections.Counter()
    a, stay_out = sys.argv[1:], set()
    while "--leave-out" in a:
        i = a.index("--leave-out")
        stay_out |= E.findings(a[i + 1])
        del a[i:i + 2]
    for h, e in json.load(gzip.open(a[0], "rt"))["hops"].items():
        r = "named in a findings file" if h in stay_out and e.get("verdict") == "in" else why_not(h, e, m)
        if r:
            left[r] += 1
        else:
            take[h] = {"cells": sorted(map(list, e["class code"])), "held-out uses": e["half-B uses"]}
    if not take:
        raise SystemExit("entrym9k: no hop taken")
    about = "M9K output entry (#106, C10LP_ENTRY106, off by default): mapping/entrym9k.py"
    json.dump({"_about": about, **{h: t["cells"] for h, t in sorted(take.items())}}, open(os.path.join(OUT, "entry106_codes.json"), "w"), indent=0)
    json.dump({"_about": about, "keys": {}, "heldout": dict(sorted(take.items()))}, open(os.path.join(OUT, "entry106_keys.json"), "w"), indent=0)
    with gzip.GzipFile(os.path.join(HERE, "docs", "goal_d", "existence_m9kout.json.gz"), "wb", mtime=0) as f:
        f.write(json.dumps({"_what": "M9K output switches routed by Quartus in >= 10 measurement and >= 10 held-out ROM builds "
                                     "(#106; benny, results/m9kroutes/out_entry)", "exists": sorted(take), "refused": {}}).encode())
    print(f"{len(take)} hops taken; left out: {dict(left.most_common())}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
