#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#84: the filter for reused feature bits refuses a PIP when any one condition fails, and a kind when the audit isn't enough.  With Kepler's 2 January cases."""
import copy
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "mapping"))
import reusegate as G

PIP = "C4_X20_Y9_N0_I1->R4_X21_Y10_N0_I2"
NONE = (set(), set())
B = [{"build": "b1", "driver": "d1", "on": ["c1"]}, {"build": "b2", "driver": "d2", "on": ["c2"]}]
GOOD = {"class": "k", "gap": 40, "other_shape": False, "certified_into": True, "own": {"verdict": "agree", "builds": B},
        "measured": [{"pip": f"C4_X{x}_Y9_N0_I1->R4_X{x + 1}_Y10_N0_I2", "gap": 40, "bits": "s1", "runs": 2, "flag": False} for x in (14, 23, 30)]}


def but(**kw):
    return {**copy.deepcopy(GOOD), **kw}


def meas(i, **kw):
    r = copy.deepcopy(GOOD)
    r["measured"][i].update(kw)
    return r


def own(builds, verdict="agree"):
    return but(own={"verdict": verdict, "builds": builds})


def bd(name, driver, *on):
    return {"build": name, "driver": driver, "on": list(on)}


assert G.refuse(PIP, GOOD, NONE) is None
BAD = {"flag set": meas(0, flag=True), "flag null": meas(0, flag=None), "flag 0": meas(0, flag=0), "one run": meas(1, runs=1), "no answer": meas(2, bits=None), "differs": meas(2, bits="s2"),
       "same position twice": meas(2, pip=GOOD["measured"][0]["pip"]), "two positions": but(measured=GOOD["measured"][:2]), "a fourth in one run": but(measured=GOOD["measured"] + [{**GOOD["measured"][0], "pip": PIP, "runs": 1}]),
       "measured on another kind": meas(0, pip="R4_X14_Y9_N0_I1->R4_X15_Y10_N0_I2"), "no class": but(**{"class": None}), "gap not a whole number": but(gap=40.0), "gap not measured": but(gap=50),
       "rejected": own(B, "predicted bit off"), "undecidable": own(B, "undecidable"), "one build": own(B[:1]), "one build three times": own(B[:1] * 3), "the same again under other names": own([bd(f"b{i}", "d1", "c1") for i in range(3)]),
       "three builds, one driver": own([bd(f"b{i}", "d1", f"c{i}") for i in range(3)]), "two, one driver": own([bd("b1", "d1", "c1"), bd("b2", "d1", "c2")]), "shared continuation": own([bd("b1", "d1", "c1", "c3"), bd("b2", "d2", "c2", "c3")]),
       "no continuation known": own([bd("b1", "d1"), B[1]]), "driver not known": own([bd("b1", None, "c1"), B[1]]), "no certified way in": but(certified_into=False), "certified way in: 1": but(certified_into=1)}
for name, r in BAD.items():
    assert G.refuse(PIP, r, NONE), name
for k in GOOD:                                            # a missing field refuses
    r = copy.deepcopy(GOOD)
    del r[k]
    assert G.refuse(PIP, r, NONE), k
for k in GOOD["measured"][0]:
    r = copy.deepcopy(GOOD)
    del r["measured"][0][k]
    assert G.refuse(PIP, r, NONE), k
NAMES = {"another kind": "R4_X20_Y9_N0_I1->C4_X21_Y10_N0_I2", "no name": "p1", "rim": "C4_X36_Y9_N0_I1->R4_X37_Y10_N0_I2", "low row": "C4_X20_Y1_N0_I1->R4_X21_Y2_N0_I2",
         "in the hole": "C4_X9_Y15_N0_I1->R4_X10_Y16_N0_I2", "a row wire that reaches it": "C4_X14_Y16_N0_I1->R4_X14_Y16_N0_I2", "a column wire that reaches it": "C4_X8_Y10_N0_I1->R4_X16_Y10_N0_I2"}
for name, p in NAMES.items():
    assert G.refuse(p, GOOD, NONE), name
assert G.refuse(PIP, GOOD, ({PIP}, set())) and all(G.refuse(PIP, GOOD, (set(), {w})) for w in PIP.split("->"))
assert G.refuse(PIP, own([bd("b1", "d1", "c1"), bd("b2", "d2", "c1"), bd("b3", "d1", "c2")]), NONE) is None      # three that differ may share a continuation
bad, wires = G.held_lists()
assert len(bad) > 90000 and "C4_X1_Y6_N0_I2->R4_X2_Y6_N0_I15" in bad                                            # a PIP Quartus refused

NAMED = [f"C4_X{x}_Y{y}_N0_I{i}->R4_X{x}_Y{y}_N0_I{i}" for x in range(20, 35) for y in range(3, 27) for i in range(3)][:1000]
passed = {p: {**GOOD, "class": f"k{i % 90}", "other_shape": i % 3 == 0} for i, p in enumerate(NAMED)}
audit = {p: {"how": "probe" if i % 2 else "design", "design": f"t{i % 9}", "outcome": "equal", "own_bits": True} for i, p in enumerate(NAMED[:330])}
one = NAMED[0]


def verdict(a, p=passed):
    return G.release(p, a)["C4>R4"]


assert verdict(audit)[0], verdict(audit)
assert not G.release(passed, audit)["R4>R4"][0]           # another kind gets nothing from it
for o in ("more", "missing", "other", None):
    assert "STOP" in verdict({**audit, one: {**audit[one], "outcome": o}})[1], o
assert "STOP" in verdict({**audit, one: {"outcome": "more"}})[1]                       # 7: an incomplete record is never dropped
row = [p.replace("C4_", "R4_") for p in NAMED]                                         # 8: checks on the other kind count for their own
both = {**passed, **{p: GOOD for p in row}}
assert not verdict({p: audit[q] for p, q in zip(row, audit)}, both)[0]
mixed = G.release(both, {**audit, row[0]: {"how": "probe", "outcome": "more", "kind": "C4>R4"}})
assert mixed["C4>R4"][0] and "STOP" in mixed["R4>R4"][1]
assert "unanswered" in verdict({**audit, **{p: {"how": "probe", "outcome": "unanswered"} for p in NAMED[330:400]}})[1]      # 9
assert not verdict(audit, {p: {**r, "class": "k"} for p, r in passed.items()})[0]      # 10: one class
assert not verdict({p: {**e, "how": "design", "design": "t"} for p, e in audit.items()})[0]                                 # 10: one design
assert "STOP" in verdict({**audit, "C4_X9_Y9_N0_I1->R4_X9_Y9_N0_I2": audit[one]})[1]   # not drawn from those that passed
assert not verdict({})[0] and not verdict(dict(list(audit.items())[:299]))[0]          # 299 checks: bound 10.03
assert not verdict({p: {**e, "own_bits": False} for p, e in audit.items()})[0]
assert "risky" in verdict({p: e for p, e in zip([p for i, p in enumerate(NAMED) if i % 3], audit.values())})[1]             # none of the shape group
big = {f"C4_X{x}_Y{y}_N0_I{i}->R4_X{x}_Y{y}_N0_I{i}": GOOD for x in range(20, 35) for y in range(3, 27) for i in range(40)}
assert not verdict(audit, {**big, **passed})[0]                                        # about 14,000 PIPs need about 4,300 checks
print(f"PASS: {len(BAD) + len(NAMES)} failing conditions, missing fields, held PIPs and the audit's limits")
