#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#106's M9K output entry (mapping/entrym9k.py, C10LP_ENTRY106, off by default).
  1. the rules on a synthetic candidate: the good one is taken, each single fault keeps it out;
  2. (with out/entry106_*.json only) flag off: none is certified; flag on: all are, in the entry's own tier; no code is
     shared between two entry switches, and none shares a cell with a certified switch into another wire."""
import collections
import copy
import json
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping")]
os.environ["C10LP_GOALD"] = "1"
os.environ.pop("C10LP_ENTRY106", None)
import certify as C  # noqa: E402
import entrym9k as E  # noqa: E402
import switchmodel as S  # noqa: E402
import tablefp  # noqa: E402

ok = True


def check(name, cond, info=""):
    global ok
    ok &= bool(cond)
    print(("ok:   " if cond else "FAIL: ") + name + ("" if cond else f"  {info}"))


class NoCode:
    bits = staticmethod(lambda u, v: None)


H = "M4K_BUFFER_X13_Y10_N0_I0->LOCAL_INTERCONNECT_X12_Y10_N0_I3"
T = "third cell (measurement-only selection, holdout retest)"
U = "uses (measurement, holdout) in these builds"
pool = {"pooled": True, "sites": 7, "codes equal": True, "surviving cells": [], T: []}
good = {"verdict": "in", "class code": [[484, 211, 5], [486, 211, 5]], U: [10, 10], "sweep": "pass",
        "uses with all cells set": 10, "dual max k/K": 0.0, "far cells (half B, per site)": [[1, 2, 3]],
        "existence": {"witness (measurement)": "a", "witness (holdout)": "b"}, "pooled far test v2": pool}
check("a good candidate is taken (a neighbour's cell at its own site doesn't count once pooled)", E.why_not(H, good, NoCode) is None)
one = {**good, "pooled far test v2": {**pool, T: [{"cell": [285, -39], "absolute (this site)": [802, 2, 4]}]}}
def verdict(m, t, what="companion", hop="two-cell code", cell=(802, 2, 4)):  # noqa: E302
    return {H: {"verdict v2": hop, "cells": [{"cell": list(cell), E.COUNTS: m, "test": t, "verdict v2": what}]}}
Z, L = H.split("->")[1], "follows the destination"
yes, all_ = [15, 3, 0, 0, 30, 30], [15, 15, 0, 0, 30, 30]
two = {Z: [{(1, 1, 1)}, {(2, 2, 2)}]}
check("contrast: a third cell that is clear with the hop on both sides is accounted for", not E.unaccounted(H, one, verdict(yes, yes), {}))
check("... so is one that follows the wire, with two certified switches without it", not E.unaccounted(H, one, verdict(all_, all_, L), two))
F = {"no verdict on the cell": (verdict(yes, yes, cell=(802, 3, 4)), two), "no verdict on the hop": ({}, two),
     "clear on one side only": (verdict(yes, all_), two), "9 builds": (verdict([9, 3, 0, 0, 30, 30], yes), two),
     "hop undecided": (verdict(yes, yes, hop="undecided"), two), "one witness": (verdict(all_, all_, L), {Z: [{(1, 1, 1)}]}),
     "a witness has the cell": (verdict(all_, all_, L), {Z: [{(1, 1, 1)}, {(2, 2, 2)}, {(802, 2, 4)}]}),
     "shared": (verdict(all_, all_, "shared?"), two)}
quiet = [k for k, (v, w) in F.items() if not E.unaccounted(H, one, v, w)]
check(f"{len(F)} contrast results that don't account for it", not quiet, quiet)
F = {"verdict": {"verdict": "out"}, "9 uses": {U: [9, 10]}, "9 held out": {U: [10, 9], "uses with all cells set": 9},
     "a use without a cell": {"uses with all cells set": 9}, "sweep": {"sweep": "flag"}, "dual": {"dual max k/K": 1e-4},
     "not routed in the holdout": {"existence": {"witness (measurement)": "a"}},
     "a surviving cell": {"pooled far test v2": {**pool, "surviving cells": [[1, 2]]}},
     "a third cell": {"pooled far test v2": {**pool, T: [[1, 2]]}},
     "2 sites": {"pooled far test v2": {**pool, "sites": 2}}, "not pooled": {"pooled far test v2": {**pool, "pooled": False}},
     "codes differ between sites": {"pooled far test v2": {**pool, "codes equal": False}},
     "no third-cell search": {"pooled far test v2": {k: v for k, v in pool.items() if k != T}},
     "no far search at all": {"pooled far test v2": None}}
quiet = [k for k, f in F.items() if E.why_not(H, {**copy.deepcopy(good), **f}, NoCode) is None]
quiet += [h for h in ("LE_BUFFER_X13_Y10_N0_I0->R4_X12_Y10_N0_I3", H.replace("X13_Y10_N0_I0", "X14_Y10_N0_I0")) if E.why_not(h, good, NoCode) is None]
check(f"{len(F) + 2} faults each keep it out", not quiet, quiet)
import tempfile  # noqa: E402
with tempfile.NamedTemporaryFile("w", suffix=".json") as f:
    json.dump({"_what": "x", "leave out: a": {"(1, 'R4')": {"sites": 6, "hops": ["A->B", "C->D"]}}, "leave out: b": {"E->F": [["G->H"]]},
               "leave out: c": ["I->J"], "look at: d": {"K->L": 1}}, f)
    f.flush()
    got = E.E.findings(f.name)
check("a findings file: classes, hops and lists are read, 'look at' sections aren't", got == {"A->B", "C->D", "E->F", "I->J"}, got)
check("the flag is off by default", "entry106" not in S.entries() and "C10LP_ENTRY106" not in tablefp.settings())

p = os.path.join(HERE, "out", "entry106_codes.json")
if not os.path.exists(p):
    print("skipped: out/entry106_*.json not here (the entry isn't released)")
else:
    d = {h: frozenset(map(tuple, c)) for h, c in json.load(open(p)).items() if not h.startswith("_")}
    off = C.Strict(S.Model())
    bad = [h for h in d if not off.status(*h.split("->")).startswith("not")]
    check(f"flag off: none of the {len(d)} is certified", not bad, bad[:2])
    os.environ["C10LP_ENTRY106"] = "1"
    on = C.Strict(S.Model())
    bad = [h for h in d if on.status(*h.split("->")) != "measured in the corpus, held out (goal D)"]
    check("flag on: all are, in the entry's own tier", not bad, bad[:2])
    by = collections.defaultdict(set)
    for h, c in d.items():
        for x in c:
            by[x].add(h)
    twin = [(h, o) for h, c in d.items() for o in set.union(*(by[x] for x in c)) if o != h and d[o] == c]
    check("no two entry switches have the same code", not twin, twin[:2])
    cross = [(h, o) for x, hs in by.items() for h in hs for o in hs if h.split("->")[1] != o.split("->")[1]]
    check("no cell is shared by entry switches into different wires", not cross, (len(cross), cross[:2]))
    s = os.path.join(HERE, "out", "strict_switches_goald.json")
    if os.path.exists(s):
        hit = [(h, o) for o, c in json.load(open(s)).items() for x in c for h in by.get(tuple(x), ()) if o not in d and h.split("->")[1] != o.split("->")[1]]
        check("no cell is shared with a certified switch into another wire", not hit, (len(hit), hit[:3]))
print("PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)
