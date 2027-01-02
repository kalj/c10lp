# SPDX-License-Identifier: GPL-3.0-or-later
"""LEs whose two output buffers don't both lead anywhere (#96).  An LE that hands out its LUT's and its register's output as two signals needs
both buffers; of some buffers only a few wires are reachable over certified switches, and a signal that has to leave through one can't be routed
(PicoRV32: 41 such LEs, nearly every placement failed on one)."""
import collections
import json
import os
import re

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WIDE = 5000                                              # wires: a buffer leads somewhere if it gets to one that reaches so many (either 30 or 35,000)


def weak() -> dict:
    """{"x,y": [LEs without two good buffers]}"""
    dn = collections.defaultdict(list)
    for h in json.load(open(os.path.join(HERE, "out", "strict_switches_goald.json"))):
        if "->" in h:
            u, v = h.split("->")
            if v.startswith(("R4_", "C4_")) and u.startswith(("LE_BUFFER", "R4_", "C4_")):
                dn[u].append(v)
    far = {}                                             # {wire: does it reach WIDE others?}

    def wide(w):
        if w not in far:
            seen, todo = {w}, [w]
            while todo and len(seen) < WIDE:
                for x in dn.get(todo.pop(), ()):
                    if far.get(x):
                        far[w] = True
                        return True
                    if x not in seen:
                        seen.add(x)
                        todo.append(x)
            far[w] = len(seen) >= WIDE
        return far[w]
    good = collections.Counter()
    for u in list(dn):
        if m := re.match(r"LE_BUFFER_X(\d+)_Y(\d+)_N0_I(\d+)$", u):
            good[int(m[1]), int(m[2]), int(m[3]) // 2] += any(map(wide, dn[u]))
    labs = {k[:2] for k in good}
    return {f"{x},{y}": [n for n in range(16) if good[x, y, n] < 2] for x, y in sorted(labs)}
