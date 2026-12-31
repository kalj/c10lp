#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#106, the M9K entry (C10LP_ENTRY106, off by default; needs Karl's decision): the switches next to a block RAM, measured on
ROM builds and checked on builds the measurement didn't see.  Outputs: M4K_BUFFER -> R4 / C4 / local line.  Inputs: R4 / C4 ->
the block's own local lines, and local line -> clock / control input.  From benny's candidate files (results/m9kroutes/
out_entry and in_entry, entry_candidates_v3.json.gz):

  entrym9k.py CANDIDATES.json.gz [...] [--leave-out FINDINGS.json ...]   -> out/entry106_codes.json, out/entry106_keys.json, docs/goal_d/existence_m9kout.json.gz

The rules are the edge entry's (entryedge.why_not): >= 10 uses on each side, every cell set in all of them, a dual of 0,
the sweep passed, no far cell.  The far-cell search is pooled over the sites of a class: the ROM builds of one site are too
alike to tell a missing cell from a neighbour's, while a cell of the code must repeat at (nearly) every site.  A class too
small to pool, with codes that differ between its sites, or with a possible third cell is out.  Quartus's own routes in those builds are the evidence that the switch exists."""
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
_HOP = re.compile(r"M4K_BUFFER_X(13|25)_Y\d+_N0_I\d+->(?:R4|C4|LOCAL_INTERCONNECT)_X\d+_Y\d+_N0_I\d+$"
                  r"|(?:R4|C4)_X\d+_Y\d+_N0_I\d+->LOCAL_INTERCONNECT_X(13|25)_Y\d+_N0_I\d+$"
                  r"|LOCAL_INTERCONNECT_X(13|25)_Y\d+_N0_I\d+->M4K_LEFT_CONTROL_INPUT_X(13|25)_Y\d+_N0_I\d+$")


def why_not(h: str, e: dict, model) -> str | None:
    if e.get("verdict") == "in" and not _HOP.match(h):
        return "not a switch at an M9K"
    p = e.get("pooled far test v2") or {}
    third = "third cell (measurement-only selection, holdout retest)"
    if e.get("verdict") == "in":
        if not p.get("pooled") or p.get("sites", 0) < 3 or not p.get("codes equal") or "surviving cells" not in p or third not in p:
            return "pooled far search incomplete"
        ex = e.get("existence") or {}
        if not ex.get("witness (measurement)") or not ex.get("witness (holdout)"):
            return "not shown to exist on both sides"
    a, b = e.get("uses (measurement, holdout) in these builds") or (0, 0)
    e = {k: v for k, v in e.items() if not k.startswith("far cells")}
    e.update({"half-A uses": a, "half-B uses": b, "far cells": (p.get("surviving cells") or []) + (p.get(third) or [])})
    if e.get("sweep") == "pass":                         # every cell set in every holdout use (the input file has no count)
        e.setdefault("uses with all cells set", b)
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
    for h, e in (x for f in a for x in json.load(gzip.open(f, "rt"))["hops"].items()):
        r = "named in a findings file" if h in stay_out and e.get("verdict") == "in" else why_not(h, e, m)
        if r:
            left[r] += 1
        else:
            take[h] = {"cells": sorted(map(list, e["class code"])), "held-out uses": e["uses (measurement, holdout) in these builds"][1]}
    if not take:
        raise SystemExit("entrym9k: no hop taken")
    about = "M9K entry (#106, C10LP_ENTRY106, off by default): mapping/entrym9k.py"
    json.dump({"_about": about, **{h: t["cells"] for h, t in sorted(take.items())}}, open(os.path.join(OUT, "entry106_codes.json"), "w"), indent=0)
    json.dump({"_about": about, "keys": {}, "heldout": dict(sorted(take.items()))}, open(os.path.join(OUT, "entry106_keys.json"), "w"), indent=0)
    with gzip.GzipFile(os.path.join(HERE, "docs", "goal_d", "existence_m9kout.json.gz"), "wb", mtime=0) as f:
        f.write(json.dumps({"_what": "Switches at the M9Ks routed by Quartus in >= 10 measurement and >= 10 held-out ROM builds "
                                     "(#106; benny, results/m9kroutes/out_entry, in_entry)", "exists": sorted(take), "refused": {}}).encode())
    print(f"{len(take)} hops taken; left out: {dict(left.most_common())}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
