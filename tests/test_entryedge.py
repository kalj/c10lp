#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#74's edge C4 entry (mapping/entryedge.py, C10LP_ENTRY74, on by default in goal D since 2026-12-31).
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
os.environ.pop("C10LP_ENTRY74", None)                    # the default; the comparisons with the entry off set it to 0
os.environ["C10LP_ENTRY106"] = "0"                          # the ROM entry adds switches of its own (tests/test_entrym9k.py)
os.environ["C10LP_ENTRY56"] = "0"                           # so does the #56 entry: 554 of the PIPs #74 adds are certified through it (2 Jan)
os.environ["C10LP_RAM106"] = "0"                            # and so does the RAM entry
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
          "dual above 0": {"dual max k/K": 1e-5}, "a far cell": {"far cells": [[9, 9, 9]]},
          "a far cell on half B": {"far cells (half A)": [], "far cells (half B)": [[9, 9, 9]]}}
quiet = [k for k, f in faults.items() if E.why_not(H, {**copy.deepcopy(good), **f}, NoCode) is None]
quiet += [h for h in ("R4_X10_Y3_N0_I5->C4_X11_Y7_N0_I3", "LOCAL_INTERCONNECT_X1_Y1_N0_I2->C4_X1_Y0_N0_I2",
                      "R24_X10_Y3_N0_I5->C4_X11_Y0_N0_I30") if E.why_not(h, good, NoCode) is None]
none = {k: v for k, v in good.items() if k != "far cells"}
quiet += ["no far search"] if E.why_not(H, none, NoCode) is None else []
check(f"{len(faults) + 4} faults each keep it out", not quiet, quiet)
check("a hop the model has a code for is left alone", E.why_not(H, good, HasCode) is not None)

one = {**good, "class code": [[420, 208, 7]]}
got = [E.one_cell(H, good, {}), E.one_cell(H, one, {H: {"set in every use": []}}), E.one_cell(H, one, {}),
       E.one_cell(H, one, {H: {"set in every use": [[1, 2, 3]]}})]
check("a one-cell code needs a clean scan for a lost cell", got[:2] == [None, None] and all(got[2:]), got)
same = type("M", (), {"bits": staticmethod(lambda u, v: [tuple(c) for c in good["class code"]])})
want = E.WANTS_MEASUREMENT[1]
got = [E.confirms(H, good, same, lambda u, v: want), E.confirms(H, good, HasCode, lambda u, v: want),
       E.confirms(H, good, same, lambda u, v: "not: held (x)"), E.confirms(H, good, same, lambda u, v: "measured here")]
check("a model code confirmed at its position is taken; a differing one, a held hop and a certified one aren't",
      got[0] is None and all(got[1:]), got)

p = os.path.join(HERE, "out", "entry74_codes.json")
check("on by default, in the certifier and in the fingerprint", "entry74" in S.entries() and tablefp.settings().get("C10LP_ENTRY74") == "1")
os.environ["C10LP_ENTRY74"] = "0"
check("=0 turns it off in both", "entry74" not in S.entries() and tablefp.settings().get("C10LP_ENTRY74") == "0")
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
    r.update({x: on.status(*x.split("->")) for x in on.heldout})
    own = [h for h, t in r.items() if t.startswith("measured in the corpus, held out; ")]
    other = [(h, t) for h, t in r.items() if t == "measured for its class"]          # earlier evidence, checked first
    check(f"flag on: all {len(r)} certified, {len(own)} in the entry's own tier, {len(other)} by their class's measurement",
          len(own) + len(other) == len(r) and len(other) < 20, [x for x in r.items() if x[1].startswith("not")][:2])
    os.environ["C10LP_ENTRY74_SEEN"] = "1"
    only = C.Strict(S.Model())
    del os.environ["C10LP_ENTRY74_SEEN"]
    got = {x for x in on.heldout if not only.status(*x.split("->")).startswith("not")}
    check(f"C10LP_ENTRY74_SEEN=1: exactly the {len(on.edge_seen)} used switches", got == on.edge_seen, sorted(got ^ on.edge_seen)[:2])
    conf = [x for x in on.heldout if x not in d]
    bad = [x for x in conf if not off.status(*x.split("->")).startswith("not")]
    bad += [x for x in conf if on.status(*x.split("->")).startswith("not")]
    check(f"{len(conf)} confirmed model codes: refused with the flag off, certified with it on", not bad, bad[:2])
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
# the mux block (rd270156's false certificate, 31 Dec): the real mux, C4_X17_Y0_I27
I27 = {"C4_X17_Y2_I18": [(927, 125, 7), (929, 125, 7)], "R4_X15_Y2_I26": [(930, 124, 7)], "R4_X16_Y2_I26": [(927, 124, 7), (929, 125, 7)],
       "R4_X17_Y2_I25": [(927, 125, 7), (928, 125, 7)]}
stray = {**I27, "C4_X17_Y1_I54": [(923, 85, 7), (930, 125, 7)]}
check("rd270156's code is refused, and only it", E.off_block(stray) == {"C4_X17_Y1_I54": "a cell outside the mux block"}, E.off_block(stray))
check("... with its real cell alone it fits", E.off_block({**I27, "C4_X17_Y1_I54": [(930, 125, 7)]}) == {})
two = {**stray, "R4_X17_Y2_I25": [(927, 125, 7), (940, 20, 7)]}
check("two stray codes: the whole mux is refused", set(E.off_block(two)) == set(two), E.off_block(two))
check("fewer than two other inputs: refused", len(E.off_block(dict(list(I27.items())[:2]))) == 2)
check("a block across a plane boundary fits", E.off_block({"a": [(787, 252, 7), (788, 2, 6)], "b": [(787, 252, 7)], "c": [(789, 2, 6)]}) == {})
print("PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)
