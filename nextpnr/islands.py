# SPDX-License-Identifier: GPL-3.0-or-later
"""Island LABs (#95, 2026-12-28): LABs none of whose local lines (LOCAL_INTERCONNECT) the certified graph reaches from
outside the LAB.  Logic placed there can take inputs only from its own LAB, so a net from elsewhere into it has no
certified route at all (the whole-die sweep's 'routing: no path' refusals: every such net had a sink in one).

Derived from the active mode's strict table (out/strict_switches_goald.json for goal D, strict_switches.json for goal
C), not listed (Kepler on #95): a forward search from the LE outputs of a block of interior LABs (X10-29, Y10-19) over
the certified PIPs; a LAB whose local lines are all unreached is an island.  The set shrinks by itself as coverage
certifies drivers into those LABs.  Cached next to the table, keyed by its content hash, written atomically.

Not used by placement: as a strict placement guard (keep island LABs out of regions) it was measured on #95's 20
whole-die designs of <= 300 registers (2026-12-28): 16 certified with it against 17 without, none gained; the five
'no path' designs then failed on congestion after 900 s instead of 14-57 s.  Kept for the count of unusable LEs (#48)
and as a coverage target (#84: certify drivers into the bottom row)."""
from __future__ import annotations

import collections
import hashlib
import json
import os
import re
import threading

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOURCE = (range(10, 30), range(10, 20))                 # interior LABs whose LE outputs seed the search
MIDDLE = (range(22, 23), range(10, 11))                 # few(): one LAB; SOURCE holds LABs beside the hole, which would count as reached from themselves
_LI = re.compile(r"LOCAL_INTERCONNECT_X(\d+)_Y(\d+)_")
_LE = re.compile(r"LE_BUFFER_X(\d+)_Y(\d+)_")


def table() -> str:
    return os.path.join(HERE, "out", "strict_switches_goald.json" if os.environ.get("C10LP_GOALD") == "1"
                        else "strict_switches.json")


def reached(pips, source=SOURCE) -> dict:
    """{LAB (x, y): how many of its local lines certified PIPs 'u->v' reach from the LE outputs of the source LABs}."""
    g, li = collections.defaultdict(list), collections.defaultdict(set)
    for k in pips:
        if "->" not in k:
            continue
        u, v = k.split("->")
        g[u].append(v)
        m = _LI.match(v)
        if m:
            li[(int(m[1]), int(m[2]))].add(v)
    src = []
    for u in g:
        m = _LE.match(u)
        if m and int(m[1]) in source[0] and int(m[2]) in source[1]:
            src.append(u)
    seen, st = set(src), list(src)
    while st:
        for v in g.get(st.pop(), ()):
            if v not in seen:
                seen.add(v)
                st.append(v)
    return {lab: len(ws & seen) for lab, ws in li.items()}


def compute(pips) -> set:
    """Island LABs (x, y) of a set of certified PIPs 'u->v'."""
    return {lab for lab, n in reached(pips).items() if not n}


def few(n: int, path: str | None = None) -> set:
    """#115: LABs with fewer than n local lines reached, islands included: the router gets stuck where the placer fills them.  Cached as islands()."""
    path = path or table()
    key = hashlib.sha256(open(path, "rb").read()).hexdigest()
    cp = path + ".reached.json"
    try:
        d = json.load(open(cp))
        if d.get("key") == key:
            return {(x, y) for x, y, k in d["reached"] if k < n}
    except (OSError, ValueError, KeyError, TypeError):
        pass
    r = {lab: k for lab, k in reached(json.load(open(path)), MIDDLE).items() if lab[1]}        # (row 0 has pins, no LABs)
    tmp = f"{cp}.{os.getpid()}.{threading.get_ident()}"
    json.dump({"key": key, "reached": sorted([x, y, k] for (x, y), k in r.items())}, open(tmp, "w"))
    os.replace(tmp, cp)
    return {lab for lab, k in r.items() if k < n}


def islands(path: str | None = None) -> set:
    path = path or table()
    key = hashlib.sha256(open(path, "rb").read()).hexdigest()
    cp = path + ".islands.json"
    try:
        d = json.load(open(cp))
        if d.get("key") == key:
            return {tuple(t) for t in d["islands"]}
    except (OSError, ValueError, KeyError, TypeError):
        pass
    isl = compute(json.load(open(path)))
    tmp = f"{cp}.{os.getpid()}"
    json.dump({"key": key, "islands": sorted(isl)}, open(tmp, "w"))
    os.replace(tmp, cp)
    return isl
