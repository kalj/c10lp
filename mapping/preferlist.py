#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The switches a validation batch should steer the router onto (issue #5): strict switches no validated design has
used (out/validated_switches.json), with the target inside a box (default the measured area X4-X9 / Y8-Y14).
nextpnr/c10lp_arch_gen.py prices them at a quarter with C10LP_PREFER=FILE (a validation database only: the certified
set is the same, and the Quartus cross-check tests every route).

  preferlist.py [X0,Y0,X1,Y1]        -> out/prefer_unexercised.json
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(HERE, "out")


def main() -> int:
    x0, y0, x1, y1 = map(int, (sys.argv[1] if len(sys.argv) > 1 else "4,8,9,14").split(","))
    sw = json.load(open(os.path.join(OUT, "strict_switches.json")))
    used = set(json.load(open(os.path.join(OUT, "validated_switches.json")))["switches"])
    pick = []
    for k in sw:
        if k in used:
            continue
        m = re.search(r"->\w+?_X(\d+)_Y(\d+)_", k)
        if m and x0 <= int(m[1]) <= x1 and y0 <= int(m[2]) <= y1:
            pick.append(k)
    json.dump(sorted(pick), open(os.path.join(OUT, "prefer_unexercised.json"), "w"), indent=0)
    print(f"{len(pick)} unexercised strict switches with the target in {x0},{y0},{x1},{y1} -> out/prefer_unexercised.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
