#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Classify the wrong bits of standard-mode builds by feature family (#89).

Reads only data: the committed mode-comparison records (out/modecmp_*.json: per design, the line
"core bits differing N | ours 1: [(frame, byte, plane), ...]"), the feature-bit table exported by
checks/own77/export_bits.py (one line per PIP: bits, status) and a list of LUT mask cells
[[frame, byte, plane, x, y, n], ...].  Imports nothing from the main flow.

  python3 classify.py TABLE.jsonl.gz LUT.json RECORD.json [RECORD.json ...] [--unhonoured BRANCHES.json] [--json OUT]

--unhonoured: the record of branches Quartus did not follow ([{"design", "path": [node, ...]}, ...], e.g.
out/f89_unhonoured_20261227.json).  A cell on our side that is a code bit of a hop of such a branch of the same design
is "rerouted": Quartus routed that branch another way, so the cell says nothing about any code.  A hop that Quartus
is never seen to use is not in the table; its bits are unknown here, but they lie in its destination's mux, so a cell
owned by any PIP with the same destination as a hop of such a branch counts as rerouted too ("by destination").

Family of a cell (first that applies):
  mode bit                      (47, 197, 4): set by the route-constraint mode of the cross-check build, not a wrong bit
  rerouted                      our side only, with --unhonoured: see above
  routing, certified owner      the cell is a code bit of at least one PIP certified today
  routing, uncertified owners   a code bit of PIPs none of which is certified today
  LUT mask                      one of the 16 mask cells of an LE
  other                         no PIP of the table and no LUT mask has it (LE / LAB configuration, clock, unknown)

A record line is cut at 200 characters, so only part of each design's cells is listed; the script counts what
is listed and reports the stated totals beside it.  It cannot tell an honoured branch from an unhonoured one
(the records hold no routes); see SPEC.md for what follows from that.
"""
import collections
import gzip
import json
import re
import sys


def load_table(path):
    own = collections.defaultdict(list)                    # cell -> [(pip, certified)]
    bits = {}
    for line in gzip.open(path, "rt"):
        r = json.loads(line)
        cert = not r["status"].startswith("not")
        bits[r["pip"]] = [tuple(b) for b in r["bits"] or ()]
        for b in bits[r["pip"]]:
            own[tuple(b)].append((r["pip"], cert))
    return own, bits


def cells_of(step):
    """-> (stated total, [(side, cell)]) of one 'core bits differing' line; side 'ours' or 'quartus'."""
    m = re.match(r"core bits differing (\d+)", step)
    if not m:
        return None
    out = []
    for part in step.split("|")[1:]:
        side = "ours" if part.strip().lower().startswith("ours") else "quartus"
        out += [(side, tuple(map(int, c))) for c in re.findall(r"\((\d+), (\d+), (\d+)\)", part)]
    return int(m.group(1)), out


MODE_BIT = (47, 197, 4)


def rerouted_cells(branches, bits):
    """-> {design: cells of the code bits of every hop on its unhonoured branches, and of every PIP of the table
    that shares a destination with such a hop}"""
    out = collections.defaultdict(set)
    dest = collections.defaultdict(set)
    for b in branches:
        p = b["path"]
        dest[b["design"]].update(p[1:])
        for u, v in zip(p, p[1:]):
            out[b["design"]].update(bits.get(f"{u}->{v}", ()))
    bydest = collections.defaultdict(set)
    for p, bs in bits.items():
        bydest[p.split("->")[1]].update(bs)
    for d, vs in dest.items():
        for v in vs:
            out[d] |= bydest.get(v, set())
    return out


def family(cell, own, lut, side="ours", rer=()):
    if cell == MODE_BIT:
        return "mode bit"
    if side == "ours" and cell in rer:
        return "rerouted"
    o = own.get(cell)
    if o:
        return "routing, certified owner" if any(c for _, c in o) else "routing, uncertified owners"
    return "LUT mask" if cell in lut else "other"


def run(own, lut, records, rer=None):
    rer = rer or {}
    res = {"designs": 0, "designs with wrong bits": 0, "stated wrong bits": 0, "cells listed": 0,
           "families": collections.Counter(), "sides": collections.Counter(), "designs per family": collections.Counter(),
           "certified owners": collections.Counter()}
    for d in records:
        for name, v in d.items():
            st = v.get("standard") if isinstance(v, dict) else None
            if not st:
                continue
            res["designs"] += 1
            steps = st.get("steps") or []
            if isinstance(steps, str):
                steps = [steps]
            for s in steps:
                c = cells_of(s)
                if not c:
                    continue
                res["designs with wrong bits"] += 1
                res["stated wrong bits"] += c[0]
                seen = set()
                for side, cell in c[1]:
                    f = family(cell, own, lut, side, rer.get(name, ()))
                    res["cells listed"] += 1
                    res["families"][f] += 1
                    res["sides"][f"{side} | {f}"] += 1
                    seen.add(f)
                    if f == "routing, certified owner" and side == "ours":
                        for p, cert in own[cell]:
                            if cert:
                                res["certified owners"][p] += 1
                for f in seen:
                    res["designs per family"][f] += 1
    return res


if __name__ == "__main__":
    a = sys.argv[1:]
    js = a.pop(a.index("--json") + 1) if "--json" in a else None
    un = a.pop(a.index("--unhonoured") + 1) if "--unhonoured" in a else None
    a = [x for x in a if x not in ("--json", "--unhonoured")]
    own, bits = load_table(a[0])
    rer = rerouted_cells(json.load(open(un)), bits) if un else None
    lut = {tuple(x[:3]) for x in json.load(open(a[1]))}
    r = run(own, lut, [json.load(open(p)) for p in a[2:]], rer)
    print(f'{r["designs"]} designs, {r["designs with wrong bits"]} with wrong bits; stated {r["stated wrong bits"]}, '
          f'listed in the records {r["cells listed"]}')
    for f, n in r["families"].most_common():
        print(f"  {n:5d}  {f}  (in {r['designs per family'][f]} designs)")
    for f, n in sorted(r["sides"].items()):
        print(f"         {n:5d}  {f}")
    print("  distinct certified PIPs owning a cell of our side that is not rerouted:", len(r["certified owners"]))
    if js:
        json.dump({k: (dict(v) if isinstance(v, collections.Counter) else v) for k, v in r.items()}, open(js, "w"), indent=1)
