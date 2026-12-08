#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Goal C (C2, bigger designs): which LABs each LE slot reaches over strictly accepted switches only, for a
connectivity-aware placement (nextpnr/strictplace.py).

For every LAB in the window and every LE slot (both buffers of the slot), a search over the normal routing graph
(mapping/strictgap.py: tile pips made absolute) using only pips certify.Strict accepts; a LAB counts as reached when
one of its LAB lines is.  Within the source LAB itself the LE's own local line always reaches (not listed).
  labconn.py [X0,Y0,X1,Y1]        (default the measured area 4,8,9,14) -> out/labconn.json
Output: {"x,y,slot": [[tx, ty], ...]} (slot = LE slot n = 0, 2, ..., 30; LE13 / LE15 left out as in strict mode).
"""
import collections
import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("mapping", "lib", "flow", "nextpnr")]
OUT = os.path.join(HERE, "out")


def _tile(xy):
    import regionscore as RS
    return RS._tile(xy)


def main() -> int:
    import strictgap as SG
    box = tuple(map(int, (sys.argv[1] if len(sys.argv) > 1 else "4,8,9,14").split(",")))
    x0, y0, x1, y1 = box
    labs = sorted((x, y) for x in range(x0, x1 + 1) for y in range(y0, y1 + 1) if (x, y) in SG.labs)
    # the graph over the window plus a margin (routes may leave the box and come back)
    need = sorted({(x + dx, y + dy) for x, y in labs for dx in range(-5, 6) for dy in range(-6, 7)} & SG.labs)
    g = collections.defaultdict(list)
    with ProcessPoolExecutor(int(os.environ.get("JOBS", "12"))) as ex:
        for pips in ex.map(_tile, need, chunksize=4):
            for u, v, c in pips or ():
                if c == 0:                               # strictly accepted only
                    g[u].append(v)
    inbox = set(labs)
    out = {}
    for sx, sy in labs:
        for slot in range(0, 32, 2):
            if slot // 2 in (13, 15):
                continue
            start = [f"LE_BUFFER_X{sx}_Y{sy}_N0_I{b}" for b in (slot, slot + 1)]
            seen, todo, reach = set(start), list(start), set()
            while todo:
                u = todo.pop()
                pu = SG.S.parse(u)
                if pu and pu[0] == "LOCAL_INTERCONNECT":
                    if (pu[1], pu[2]) in inbox and (pu[1], pu[2]) != (sx, sy):
                        reach.add((pu[1], pu[2]))
                    continue                             # a LAB line feeds LUT inputs only
                for v in g.get(u, ()):
                    if v not in seen:
                        seen.add(v)
                        todo.append(v)
            out[f"{sx},{sy},{slot}"] = sorted(reach)
    json.dump({"box": list(box), "reach": out}, open(os.path.join(OUT, "labconn.json"), "w"))
    n = [len(v) for v in out.values()]
    print(f"{len(labs)} LABs, {len(out)} LE slots: reach {sum(n) / max(len(n), 1):.1f} of {len(labs) - 1} other LABs "
          f"on average -> out/labconn.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
