#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Goal C (R4): rank placement regions by strict connectivity before running nextpnr.

For each candidate region (2 x 2, 3 x 2 and 2 x 3 LAB boxes where D5 has a certifiable output path; "pins": the
input pins with a certifiable pin path into the box, for choosing regions per design;
mapping/strictsearch.py candidates on the strict pin path set), the share of (source LAB, LE slot, target LAB)
connections inside it that have a path of accepted switches only (mapping/strictgap.py, cost 0).  The normal routing
graph is built once over the die (tile pips of every LAB, in parallel).

  regionscore.py [--top N]          -> out/regionscore.json (C10LP_GOALD=1: out/regionscore_goald.json)
"""
import json
import os
import re
import sys
from concurrent.futures import ProcessPoolExecutor

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("mapping", "lib", "flow", "nextpnr")]
OUT = os.path.join(HERE, "out")
_G = None


def _tile(xy):
    global _G
    import strictgap as SG
    if _G is None:
        _G = True
    out = []
    try:
        import stwalk                                    # the shared walk (issue #23)
        pips = stwalk.tile(*xy)
    except Exception:                                    # noqa: BLE001  (a LAB the generator can't price here)
        return None
    for s, d in pips:
        u, v = SG.absn(s, *xy), SG.absn(d, *xy)
        if u and v:
            out.append((u, v, 0 if not SG.st.status(u, v).startswith("not") else 1))
    return out


PINS = {"PIN_N3": "A", "PIN_P3": "B", "PIN_R3": "C", "PIN_T3": "D"}


def certifiable_boxes():
    import strictgap as SG
    S, st = SG.S, SG.st
    d = json.load(open(os.path.join(OUT, "iopaths.json")))

    def bad(nodes):
        return any(S.parse(a) and S.parse(b) and a != b and not a.startswith(("IOPAD", "IOIBUF"))
                   and st.status(a, b).startswith("not") for a, b in zip(nodes, nodes[1:]))
    labs = {}
    for key, path in d["input"].items():
        if not bad(path):
            pin, line = key.split("|")
            m = re.match(r"LOCAL_INTERCONNECT_X(\d+)_Y(\d+)", line)
            labs.setdefault(pin, set()).add((int(m[1]), int(m[2])))
    dl = {tuple(map(int, re.match(r"LE_BUFFER_X(\d+)_Y(\d+)", b).groups())) for b, p in d["output"].items()
          if not bad([b] + p)}
    out = []
    for w, h in ((2, 2), (3, 2), (2, 3), (3, 3), (4, 3), (3, 4)):   # big boxes: a fallback for designs the small ones refuse
        for x in range(1, 40):
            for y in range(1, 28):
                box = {(x + i, y + j) for i in range(w) for j in range(h)}
                if dl & box:                         # D5 needs an output path; the pins a design uses are
                    out.append((sorted(box), sorted(PINS[p] for p in labs if labs[p] & box)))   # checked per design
    return out


def main() -> int:
    import collections
    import strictgap as SG
    boxes = certifiable_boxes()
    need = sorted({t for b, _p in boxes for t in b} | {(x + dx, y + dy) for b, _p in boxes for x, y in b
                                                   for dx in range(-4, 5) for dy in range(-4, 5)} & SG.labs)
    print(f"{len(boxes)} candidate boxes; routing graph over {len(need)} LABs", flush=True)
    g = collections.defaultdict(list)
    with ProcessPoolExecutor(int(os.environ.get("JOBS", "12"))) as ex:
        skipped = 0
        for pips in ex.map(_tile, need, chunksize=4):
            if pips is None:
                skipped += 1
                continue
            for u, v, c in pips:
                g[u].append((v, c))
    print(f"  {skipped} LABs skipped (no tile pips)", flush=True)
    res = []
    for box, pins in boxes:
        ok = tot = 0
        for s in box:
            for slot in range(0, 32, 2):
                if slot // 2 in (13, 15):
                    continue
                for t in box:
                    if t == s:
                        continue
                    r = SG.gap(g, (s[0], s[1], slot), t)
                    tot += 1
                    ok += r is not None and r[0] == 0
        res.append({"box": f"{box[0][0]},{box[0][1]},{box[-1][0]},{box[-1][1]}", "certifiable": ok, "of": tot,
                    "share": round(ok / tot, 3), "pins": "".join(pins)})
    res.sort(key=lambda r: -r["share"])
    # with C10LP_GOALD=1 (solved codes accepted) its own file: goal D's regions, not goal C's
    json.dump(res, open(os.path.join(OUT, "regionscore_goald.json" if os.environ.get("C10LP_GOALD") == "1"
                                     else "regionscore.json"), "w"), indent=0)
    for r in res[:10]:
        print(r)
    return 0


if __name__ == "__main__":
    sys.exit(main())
