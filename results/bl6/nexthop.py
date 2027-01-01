#!/usr/bin/env python3
"""hop69-run/nexthop.py: builds with R4_X7_Y1_N0_I24->C4_X6_Y0_N0_I21 (the next hop), with / without R4_X11_Y1_N0_I24->R4_X7_Y1_N0_I24,
and the two cells (280, 69), (283, 68) in each group; the wire R4_X7_Y1_N0_I24's drivers in the index."""
import sys, collections
sys.path[:0] = ["lib", "flow", "mapping", "nextpnr"]
import classsolve as CS
ix = CS.load_index(lazy=True); ROW = CS.ROW
H = ("R4_X11_Y1_N0_I24", "R4_X7_Y1_N0_I24"); N = ("R4_X7_Y1_N0_I24", "C4_X6_Y0_N0_I21"); cells = [280 * ROW + 69, 283 * ROW + 68]
c = collections.Counter(); drv = collections.Counter()
for b in range(len(ix["cells"])):
    hs = set(ix["hops"][b])
    for h in hs:
        if h[1] == "R4_X7_Y1_N0_I24":
            drv[h[0]] += 1
    if N in hs or H in hs:
        s = set(ix["cells"][b].tolist())
        c[("next hop" if N in hs else "no next hop", "hop" if H in hs else "no hop", f"cells {sum(x in s for x in cells)}")] += 1
for k, v in sorted(c.items()): print(k, v)
print("drivers of R4_X7_Y1_N0_I24:", dict(drv))
