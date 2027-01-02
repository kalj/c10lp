# SPDX-License-Identifier: GPL-3.0-or-later
"""Places for some registers in front of a wide RAM (#106, #96).  A block's data pins and write enable come in two groups with lines of their own: at
32 bits 17 pins have 17 lines with a certified way in, and some of those lines can be reached from a handful of LEs only.  The placer knows nothing
of that, and then no routing exists (measured: 38 to 40 of 43 pins reachable at once, in every placement).  So for each line that must be used and
is hard to reach, one data pin gets a pass-through LUT in an LE that reaches it."""
import collections
import json
import os
import re

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HARD = int(os.environ.get("C10LP_RAM_HARD", "12"))        # a hard line: at most so many LEs reach it over one or two wires
SPARE = 3                                                # a group with more lines to spare than this needs no help


LE = re.compile(r"LE_BUFFER_X(\d+)_Y(\d+)_N0_I(\d+)$")


def ways(lines: dict) -> dict:
    """{line: {(x, y, n): [the wires to it, nearest the LE first]}}: LEs with a certified way over one or two wires, each by its shortest ones.  Several
    ways per LE where there are"""
    up = collections.defaultdict(set)
    for h in json.load(open(os.path.join(HERE, "out", "strict_switches_goald.json"))):
        if "->" in h:
            u, v = h.split("->")
            if u.startswith(("LE_BUFFER", "R4_", "C4_")):
                up[v].add(u)
    out = {}
    for ln, us in lines.items():
        w = out[int(ln)] = collections.defaultdict(list)
        for u in sorted(us):
            for z in sorted(up[u]):
                for path, le in [((u,), z)] if z.startswith("LE_") else [((z, u), y) for y in sorted(up[z]) if y.startswith("LE_")]:
                    x, y, i = map(int, LE.match(le).groups())
                    if i // 2 not in (13, 15) and (x, y, i // 2) != (10, 10, 0):      # the LEs region_row.py leaves out
                        w[x, y, i // 2].append(path)
    return out


BUSY = set()                                             # LEs and wires given out, for all RAMs of the design


def choose(R: dict, lines: list, used: set) -> dict:
    """{line: (x, y, n)} with no LE and no wire in two ways, for as many of the lines as the search finds: the line with fewest ways left first, and
    for it the way that takes least from the others"""
    got, left, busy = {}, set(lines), BUSY
    busy |= used
    while left:
        opts = {ln: [(le, p) for le, ps in R[ln].items() if le not in busy for p in ps if not busy & set(p)] for ln in left}
        ln = min(left, key=lambda n: (len(opts[n]), n))
        left.remove(ln)
        if opts[ln]:
            le, path = min(opts[ln], key=lambda o: (sum(1 / len(opts[m]) for m in left for q in opts[m] if q[0] == o[0] or set(q[1]) & set(o[1])), len(o[1]), o))
            got[ln] = le
            busy |= {le, *path}
    return got


def places(here: dict, pins: list, placed: set) -> dict:
    """{data pin: [[x, y, n]]}: where the LUT in front of it has to sit, for one pin per hard line.  here: the site's table entry; pins: those in use;
    placed: pins with a place already."""
    R = ways(here["lines"])
    out, used = {}, {tuple(e) for p in placed for e in here["from"][p]}
    groups = collections.defaultdict(list)
    sets = [set(here["pins"][p]) for p in ("D0", "D17") if p in here["pins"]]
    for p in pins:
        if p[0] in "DW":
            g = next((i for i, x in enumerate(sets) if set(here["pins"][p]) <= x), None)
            if g is not None:
                groups[g].append(p)
    for g, ps in sorted(groups.items()):
        lines = [ln for ln in sets[g] if here["lines"].get(str(ln))]
        spare = len(lines) - len(ps)
        if spare > SPARE:
            continue
        order = sorted(lines, key=lambda ln: (len(R[ln]), ln))
        le = choose(R, [ln for ln in order[max(spare, 0):] if len(R[ln]) <= HARD], used)
        free = sorted((p for p in ps if p != "WE" and p not in placed), key=lambda p: int(p[1:]))
        for ln in sorted(le, key=lambda ln: (len(R[ln]), ln)):
            p = next((p for p in free if ln in here["pins"][p]), None)
            if p:
                free.remove(p)
                out[p] = [list(le[ln])]
                used.add(le[ln])
    print(f"RAM inputs: {len(out)} data pins through a LUT at a place that reaches a hard line", flush=True)
    return out
