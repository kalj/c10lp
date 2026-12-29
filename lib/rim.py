# SPDX-License-Identifier: GPL-3.0-or-later
"""The die's rim (#102, Kepler's rim rule; DECISIONS 2026-12-29), defined in one place: a switch is at the rim if either
end is at column X <= 2 or X >= 37, at row Y1 or Y28, or in the hole's position class.  All 21 flaws found by
2026-12-29 were there.  certify.Strict.status refuses a class-carried code at the rim without validation evidence."""
from __future__ import annotations

import functools
import re

_N = re.compile(r"_X(\d+)_Y(\d+)_")


@functools.lru_cache(maxsize=None)
def _rim_xy(x: int, y: int) -> bool:
    from indegree import pclass
    return x <= 2 or x >= 37 or y in (1, 28) or pclass(x, y).split()[0] == "hole"


def at_rim(u: str, v: str) -> bool:
    for nd in (u, v):
        m = _N.search(nd + "_")
        if m and _rim_xy(int(m[1]), int(m[2])):
            return True
    return False
