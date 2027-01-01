#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""A wire's inputs sit together: a check of a new switch's code against the released table (#106, RAM outputs).

All inputs of an R4 / C4 / local-line mux have their cells in one block of 4 frames by 2 rows (row = byte + lutpos.PLANE_START[plane]), and a block
belongs to one wire: on 1 January 2027, 86,409 released wires with two or more inputs, 561,930 cells, no exception.  So a code measured for a new
input is refused when it doesn't fit one block, doesn't fit with the wire's released inputs, equals another input's code, or reaches into another
wire's block.  A wire without a released input has no block to compare with: the answer then is ALONE, which shows less.  It can't tell a code that
was moved as a whole: 68 % of such planted faults pass (one wrong cell: 0.3 %)."""
import collections
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "lib"))
import lutpos  # noqa: E402

WIRE = re.compile(r"(R4|C4|LOCAL_INTERCONNECT)_X\d+_Y\d+_N0_I\d+$")
OWN, ALONE = "fits the wire's released inputs", "no released input to compare with"


def cells(code) -> frozenset:
    return frozenset((f, b + lutpos.PLANE_START[p]) for f, b, p in map(tuple, code))


def _fits(cs) -> bool:
    f, r = [c[0] for c in cs], [c[1] for c in cs]
    return max(f) - min(f) <= 3 and max(r) - min(r) <= 1


class Blocks:
    def __init__(self, codes):
        """codes: {(source, wire): code} of the released switches"""
        self.inputs, self.owner = collections.defaultdict(dict), {}
        for (u, v), c in codes.items():
            if c and WIRE.match(v):
                self.inputs[v][u] = cells(c)
        for v, d in self.inputs.items():
            al = frozenset().union(*d.values())
            if not _fits(al):
                raise ValueError(f"{v}: the released inputs don't fit one block")
            if len(d) > 1:                               # one input shows too little of the block
                f, r = [c[0] for c in al], [c[1] for c in al]
                for c in ((x, y) for x in range(min(f), max(f) + 1) for y in range(min(r), max(r) + 1)):
                    if self.owner.setdefault(c, v) != v:
                        raise ValueError(f"{c}: in the blocks of {v} and {self.owner[c]}")

    def check(self, u: str, v: str, code) -> tuple[bool, str]:
        new, others = cells(code), {w: c for w, c in self.inputs.get(v, {}).items() if w != u}
        if not new or not WIRE.match(v):
            return False, "no code, or not a wire with such a block"
        if not _fits(new):
            return False, "the code doesn't fit one block"
        if others and not _fits(new.union(*others.values())):
            return False, "outside the wire's block"
        if new in others.values():
            return False, "the code of another input of the wire"
        if any(self.owner.get(c, v) != v for c in new):
            return False, "in another wire's block"
        return True, OWN if others else ALONE
