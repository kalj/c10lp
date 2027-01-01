#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#106, RAM: the codes of an M9K block's input ports (data, write enable, both addresses) from ramp: builds.

  m9kramports.py [OUT.json]

A use is one port of one build with the line that drives it (Quartus's back-annotated route).  Code of (port, line): the cells, relative to
the block, set in every one of its uses, less those set in every build of that mode.  The builds are halved by seed: codes are learned on the
even seeds (>= 8 uses at >= 3 sites) and tested on the odd ones, per use:
  right      the code of the line reads set, and no other line's code of the same port does
  wrong      it isn't set
  double     another line's code reads set as well
Control: the same test with each use given the line of another use of the port; it must fail.
Codes of the first address port are known from the ROM (out/m9k_strict.json) and are compared."""
import collections
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping")]
import m9kblock as B  # noqa: E402
import m9kpatch  # noqa: E402
import m9kram  # noqa: E402



def cells(rbf: bytes, site: str) -> frozenset:
    """set cells from the block's first frame on over its whole width (the band, and the frames on the block's far side)"""
    x, y = B._site(site)
    f0 = m9kpatch.F[x]
    return frozenset((f - f0, u) for f in range(f0 + B.FIRST, B.END[x]) for u, (b, p) in B._positions(y).items()
                     if B.is_set(rbf, (f, b, p)))


def uses(path: str) -> dict:
    """{port: line} of a build: "A0".."A8", "B0".., "D0".. and "WE" (the control input's line)"""
    out = {}
    for branches in json.load(open(path[:-4] + ".rcfroutes.json"))["nets"].values():
        for x in branches:
            node, port = x["dest"][0], x["dest"][1]
            if not port.startswith("PORT") or not x["path"]:
                continue
            m = re.match(r"PORT([AB])ADDR\[(\d+)\]", port)
            if m:
                name = m[1] + m[2]
            elif port.startswith("PORTADATAIN"):
                k = re.search(r"\|(?:q_[ab]|ram_block\w*?)\[?(\d+)", node)
                name = "D" + (k[1] if k else "?" + node)
            else:
                name = {"PORTAWE": "WE"}.get(port, port)
            out[name] = x["path"][-1].rsplit("_N0_I", 1)[1] if name != "WE" else ">".join(h.split("_X")[0] + h.rsplit("_N0", 1)[1] for h in x["path"][-2:])
    return out


def main() -> int:
    recs = []
    for mode, bs in m9kram.builds().items():
        if mode == "rom":
            continue
        for (site, seed), p in sorted(bs.items()):
            if os.path.exists(p[:-4] + ".rcfroutes.json"):
                recs.append((mode, site, seed, cells(open(p, "rb").read(), site), uses(p)))
    always = {m: frozenset.intersection(*(r[3] for r in recs if r[0] == m)) for m in {r[0] for r in recs}}
    # cells set in most builds of a mode belong to something they share (the write enable's control input): a line with few uses would pick
    # them up by chance.  Left out of the addresses' and data's codes; the write enable's own codes keep them
    count = {m: collections.Counter(c for r in recs if r[0] == m for c in r[3]) for m in always}
    most = {m: {c for c, n in count[m].items() if n > 0.8 * sum(r[0] == m for r in recs)} for m in always}
    print("cells set in most builds of a mode, not all:", {m: sorted(most[m] - always[m]) for m in most})
    by = collections.defaultdict(list)
    for r in recs:
        for port, line in r[4].items():
            if r[2] % 2 == 0:
                by[port, line].append(r)
    code = {}
    for k, rs in by.items():
        if len(rs) >= 8 and len({r[1] for r in rs}) >= 3:
            code[k] = frozenset.intersection(*(r[3] - (always if k[0] == "WE" else most)[r[0]] for r in rs))
    tab, ctl = collections.defaultdict(collections.Counter), collections.Counter()
    ports, odd = collections.defaultdict(dict), collections.Counter()
    for (port, line), c in code.items():
        ports[port][line] = c
    shared = frozenset.intersection(*(frozenset(v) for v in most.values()))
    whole = lambda c: len(c - shared) == 2  # noqa: E731    # a row cell and a group cell, whatever the lines share; more: too few uses to tell
    for r in recs:
        if r[2] % 2:
            for port, line in r[4].items():
                kind = port[0] if port != "WE" else port
                c = ports[port].get(line)
                if not c:
                    tab[kind]["no code"] += 1
                    continue
                if not whole(c):                          # left out, as in the ROM: one cell is part of other lines' codes too
                    tab[kind]["one cell"] += 1
                    continue
                other = [x for x, y in ports[port].items() if x != line and whole(y) and y <= r[3]]
                if other or not c <= r[3]:
                    odd[port, line, tuple(sorted(c)), "wrong" if not c <= r[3] else "with " + ",".join(sorted(other))] += 1
                tab[kind]["wrong" if not c <= r[3] else "double" if other else "right"] += 1
                far = [y for x, y in sorted(ports[port].items()) if x != line and whole(y)]
                if far:
                    ctl["passes" if far[r[2] % len(far)] <= r[3] else "fails"] += 1
    print(len(recs), "builds;", len(code), "of", len({k for r in recs for k in r[4].items()}), "port / line pairs with a code")
    for k, v in sorted(tab.items()):
        print(f"  {k}: {dict(v)}")
    print("  control, a wrong line's code:", dict(ctl))
    print("  cells per code:", {k: sorted(collections.Counter(len(c) for (p, _l), c in code.items() if (p[0] if p != 'WE' else p) == k).items())
                                for k in sorted(tab)})
    for k, n in odd.most_common(12):
        print("   ", n, *k)
    rom = collections.defaultdict(dict)
    for x in json.load(open(os.path.join(HERE, "out", "m9k_strict.json")))["sites"].values():
        for pin, ls in x["ports"].items():
            for ln, c in ls.items():
                rom["A" + pin][ln] = frozenset(tuple(o) for o in c)
    both = [(k, c) for k, c in code.items() if k[1] in rom.get(k[0], {})]
    print("  first address port against the ROM's codes: the same", sum(c == rom[k[0]][k[1]] for k, c in both), "of", len(both))
    if len(sys.argv) > 1:
        json.dump({f"{p},{ln}": sorted(c) for (p, ln), c in sorted(code.items())}, open(sys.argv[1], "w"), indent=0)
    return 0


if __name__ == "__main__":
    sys.exit(main())
