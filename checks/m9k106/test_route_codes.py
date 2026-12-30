#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Controls for route_codes.py (#106): a synthetic block pattern at 6 sites with seeded faults."""
import collections
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import route_codes as R  # noqa: E402

fails = 0


def check(what, ok, got=""):
    global fails
    print(("ok: " if ok else "FAIL: ") + what + ("" if ok else f"  {got}"))
    fails += not ok


SITES = [(13, y) for y in (2, 3, 4)] + [(25, y) for y in (2, 3, 4)]


def world():
    """Per site: outputs I0, I1 -> R4 (same destination, a table mux at frame 10x, byte 8y) and one input hop."""
    own = collections.defaultdict(list)
    lo = {}
    codes = {}
    for x, y in SITES:
        d = f"R4_X{x}_Y{y}_N0_I3"
        a = (10 * x, 8 * y, 2)
        for i, b in enumerate([a, (a[0] + 1, a[1], 2)]):
            own[b].append((f"C4_X{x}_Y{y}_N0_I{i}->{d}", d, True))
        lo[d] = a
        codes[f"M4K_BUFFER_X{x}_Y{y}_N0_I0->{d}"] = {"uses": 20, "cells": [[a[0] + 2, a[1], 2], [a[0] + 3, a[1] + 1, 2]]}
        codes[f"M4K_BUFFER_X{x}_Y{y}_N0_I1->{d}"] = {"uses": 20, "cells": [[a[0] + 2, a[1], 2], [a[0] + 4, a[1] + 1, 2]]}
        codes[f"LOCAL_INTERCONNECT_X{x - 1}_Y{y}_N0_I5->M4K_LEFT_CONTROL_INPUT_X{x}_Y{y}_N0_I2"] = {
            "uses": 20, "cells": [[a[0] - 5, a[1] + 3, 1], [a[0] - 5, a[1] + 4, 1]]}
    return codes, own, lo


codes, own, lo = world()
r = R.run(codes, own, lo)
c = r["counts"]
check("clean pattern: 18 hops, 3 kinds, each with one code at all 6 sites, no finding",
      c["hops"] == 18 and c["kinds measured"] == 3 and c["kinds with one code at every measured site"] == 3
      and not r["findings"], c)
check("the block's input kind has no table anchor and is compared by shape", c["kinds anchored by shape only"] == 1, c)

codes, own, lo = world()
h = "M4K_BUFFER_X13_Y3_N0_I0->R4_X13_Y3_N0_I3"
codes[h]["cells"] = [[f, b + 8, p] for f, b, p in codes[h]["cells"]]            # seeded: moved one row
r = R.run(codes, own, lo)
check("a code moved one row: C1 at that site, and it is the only deviating site",
      r["counts"].get("C1 site differs") == 1 and r["sites by number of deviating kinds"] == {"X13_Y3": 1}, r["counts"])

codes, own, lo = world()
codes["M4K_BUFFER_X25_Y4_N0_I0->R4_X25_Y4_N0_I3"]["cells"] = codes["M4K_BUFFER_X13_Y2_N0_I0->R4_X13_Y2_N0_I3"]["cells"]
r = R.run(codes, own, lo)                                                        # seeded: copied to the wrong site
check("a code copied from another site: C1 and C6 (far from its anchor), and C2 (a cell of another destination's hop)",
      r["counts"].get("C1 site differs") == 1 and r["counts"].get("C6 far from anchor") == 1
      and r["counts"].get("C2 shared cell", 0) >= 1, r["counts"])

codes, own, lo = world()
own[(132, 16, 2)].append(("R4_X9_Y2_N0_I0->C4_X12_Y2_N0_I7", "C4_X12_Y2_N0_I7", True))
r = R.run(codes, own, lo)
x = r["findings"].get("C2 shared cell", [])
check("a code cell that a certified PIP into another destination has: C2, counted as certified",
      len(x) == 2 and all(e["certified"] == 1 for e in x), x)
own[(132, 16, 2)].append(("Q->R4_X13_Y2_N0_I3", "R4_X13_Y2_N0_I3", True))
check("... a table PIP into the same destination adds nothing", len(R.run(codes, own, lo)["findings"]["C2 shared cell"]) == 2)

codes, own, lo = world()
codes["M4K_BUFFER_X13_Y2_N0_I0->R4_X13_Y2_N0_I3"]["cells"].append([135, 17, 2])
codes["M4K_BUFFER_X13_Y4_N0_I1->R4_X13_Y4_N0_I3"]["cells"] = []
r = R.run(codes, own, lo)
check("a code with an extra cell and one with none: C3 twice (and C1 for the extra cell)",
      r["counts"].get("C3 size") == 2 and r["counts"].get("C1 site differs") == 1, r["counts"])

codes, own, lo = world()
codes["M4K_BUFFER_X13_Y2_N0_I0->R4_X13_Y2_N0_I3"] = {"uses": 2, "cells": [[1, 1, 1]]}
r = R.run(codes, own, lo)
check("a hop with 2 uses: C4, and its odd code is kept out of C1 and C3",
      r["counts"].get("C4 few uses") == 1 and "C1 site differs" not in r["counts"] and "C3 size" not in r["counts"], r["counts"])
check("... with --min-uses 2 it is judged", R.run(codes, own, lo, 2)["counts"].get("C1 site differs") == 1)

codes, own, lo = world()
codes["M4K_BUFFER_X13_Y2_N0_I1->R4_X13_Y2_N0_I3"]["cells"] = codes["M4K_BUFFER_X13_Y2_N0_I0->R4_X13_Y2_N0_I3"]["cells"]
r = R.run(codes, own, lo)
check("two sources into one destination with the same code: C5", r["counts"].get("C5 same code") == 1, r["counts"])

codes, own, lo = world()
for y in (2, 3, 4):                                                               # column X25 has its own code
    h = f"M4K_BUFFER_X25_Y{y}_N0_I0->R4_X25_Y{y}_N0_I3"
    codes[h]["cells"][1][0] += 1
    codes[f"M4K_BUFFER_X25_Y{y}_N0_I1->R4_X25_Y{y}_N0_I3"]["cells"][1][0] += 2
r = R.run(codes, own, lo)
pc = r["position classes"]
check("a column with its own code shows as a position class of 3 sites against 3",
      len(pc) == 2 and all(sorted(map(len, v.values())) == [3, 3] for v in pc.values()), pc)
codes["X->Y"] = {"uses": 9, "cells": []}
check("a hop that is no block hop is reported, not judged", R.run(codes, own, lo)["counts"].get("not a block hop") == 1)
codes, own, lo = world()
for x, y in SITES:
    d = f"LOCAL_INTERCONNECT_X{x}_Y{y}_N0_I7"
    a = (10 * x - 20, 8 * y, 3)
    own[a].append((f"R4_X{x - 4}_Y{y}_N0_I1->{d}", d, True))
    lo[d] = a
    codes[f"C4_X{x - 1}_Y{y}_N0_I9->{d}"] = {"uses": 9, "cells": [[a[0] + 1, a[1], 3], [a[0] + 2, a[1] + (y == 4 and x == 25), 3]]}
r = R.run(codes, own, lo)
check("a hop into the block column's own local line is a block hop, anchored by the table, and judged (C1 at X25_Y4)",
      "not a block hop" not in r["counts"] and r["counts"]["kinds measured"] == 4
      and r["sites by number of deviating kinds"] == {"X25_Y4": 1}, r["counts"])
codes["C4_X5_Y2_N0_I9->LOCAL_INTERCONNECT_X6_Y2_N0_I7"] = {"uses": 9, "cells": []}
check("... a local line in another column is not", R.run(codes, own, lo)["counts"].get("not a block hop") == 1)
codes, own, lo = world()
del lo["R4_X25_Y4_N0_I3"]
r = R.run(codes, own, lo)
check("a destination without a table anchor is compared by shape among its like, not against anchored sites (no C1)",
      "C1 site differs" not in r["counts"], r["counts"])
codes, own, lo = world()
x, y = 13, 9                                           # a 7th site whose mux straddles a plane boundary
d = f"R4_X{x}_Y{y}_N0_I3"
a = (10 * x, 250, 5)                                   # plane 5 is 251 bytes long: byte 250 is its last, then (0, 4)
own[a].append((f"C4_X{x}_Y{y}_N0_I0->{d}", d, True))
lo[d] = a
codes[f"M4K_BUFFER_X{x}_Y{y}_N0_I0->{d}"] = {"uses": 20, "cells": [[a[0] + 2, 250, 5], [a[0] + 3, 0, 4]]}
codes[f"M4K_BUFFER_X{x}_Y{y}_N0_I1->{d}"] = {"uses": 20, "cells": [[a[0] + 2, 250, 5], [a[0] + 4, 0, 4]]}
r = R.run(codes, own, lo)
check("a code straddling a plane boundary has its class's shape: no C1, no C6",
      "C1 site differs" not in r["counts"] and "C6 far from anchor" not in r["counts"], r["counts"])
codes[f"M4K_BUFFER_X{x}_Y{y}_N0_I0->{d}"]["cells"][1] = [a[0] + 3, 1, 4]
check("... and one row further across the boundary is a C1", R.run(codes, own, lo)["counts"].get("C1 site differs") == 1)
print("PASS" if not fails else f"{fails} FAILED")
sys.exit(bool(fails))
