#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#74's edge C4 entry (mapping/entryedge.py, C10LP_ENTRY74, off by default).
  1. the entry's rules on synthetic candidates: one good hop is taken; each single fault keeps it out;
  2. with the flag off nothing of the entry is in force, and the fingerprint has no trace of it;
  3. with it on: the entry's hops are certified in their own tier; one with a changed cell, too few uses, or missing from
     the hops shown to exist is refused.  (2 and 3 need out/entry74_*.json; skipped, and said so, without them.)"""
import copy
import json
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping", "nextpnr")]
os.environ["C10LP_GOALD"] = "1"
os.environ.pop("C10LP_ENTRY74", None)
import certify as C  # noqa: E402
import entryedge as E  # noqa: E402
import switchmodel as S  # noqa: E402
import tablefp  # noqa: E402

ok = True


def check(name, cond, info=""):
    global ok
    ok &= bool(cond)
    print(("ok:   " if cond else "FAIL: ") + name + ("" if cond else f"  {info}"))


class NoCode:
    bits = staticmethod(lambda u, v: None)


class HasCode:
    bits = staticmethod(lambda u, v: [(1, 2, 3)])


H = "R4_X10_Y3_N0_I5->C4_X11_Y0_N0_I30"
good = {"verdict": "in", "class code": [[420, 208, 7], [421, 209, 7]], "half-A uses": 13, "half-B uses": 10, "far cells": [],
        "uses with all cells set": 10, "sweep": "pass", "dual max k/K": 0.0}
check("a good candidate is taken", E.why_not(H, good, NoCode) is None, E.why_not(H, good, NoCode))
faults = {"verdict out": {"verdict": "out"}, "no code": {"class code": []}, "a cell twice": {"class code": [[1, 2, 3], [1, 2, 3]]},
          "9 measuring uses": {"half-A uses": 9}, "9 held-out uses": {"half-B uses": 9, "uses with all cells set": 9},
          "a use without a cell": {"uses with all cells set": 9}, "sweep flag": {"sweep": "flag"},
          "dual above 0": {"dual max k/K": 1e-5}, "a far cell": {"far cells": [[9, 9, 9]]}}
quiet = [k for k, f in faults.items() if E.why_not(H, {**copy.deepcopy(good), **f}, NoCode) is None]
quiet += [h for h in ("R4_X10_Y3_N0_I5->C4_X11_Y7_N0_I3", "LOCAL_INTERCONNECT_X1_Y1_N0_I2->C4_X1_Y0_N0_I2",
                      "R24_X10_Y3_N0_I5->C4_X11_Y0_N0_I30") if E.why_not(h, good, NoCode) is None]
check(f"{len(faults) + 3} faults each keep it out", not quiet, quiet)
check("a hop the model has a code for is left alone", E.why_not(H, good, HasCode) is not None)

p = os.path.join(HERE, "out", "entry74_codes.json")
check("the flag is off by default", "entry74" not in S.entries() and "C10LP_ENTRY74" not in tablefp.settings())
if not os.path.exists(p):
    print("skipped: out/entry74_*.json not here (the entry isn't released)")
else:
    d = {h: c for h, c in json.load(open(p)).items() if not h.startswith("_")}
    some = sorted(d)[::max(1, len(d) // 300)]
    off = C.Strict(S.Model())
    bad = [h for h in some if not off.status(*h.split("->")).startswith("not")]
    check(f"flag off: none of {len(some)} sampled entry hops is certified", not bad, bad[:2])
    os.environ["C10LP_ENTRY74"] = "1"
    on = C.Strict(S.Model())
    r = {h: on.status(*h.split("->")) for h in some}
    bad = [(h, t) for h, t in r.items() if t != "measured in the corpus, held out (goal D)"]
    check("flag on: all of them certified, in the entry's own tier", not bad, bad[:2])
    h = some[0]
    u, v = h.split("->")
    c = [tuple(x) for x in d[h]]
    check("a code with one cell moved is refused", on.status(u, v, [(c[0][0] + 1, *c[0][1:])] + c[1:], "entry").startswith("not"))
    on.heldout[h] = {**on.heldout[h], "held-out uses": 9}
    check("9 held-out uses are refused", on.status(u, v).startswith("not"))
    h2 = some[1]
    C.Strict._EXACT = C.Strict.exact_exists() - {h2}
    check("a hop not shown to exist is refused", "#77" in on.status(*h2.split("->")))
    C.Strict._EXACT = None
print("PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)
