#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#84: the filter for reused feature bits refuses a PIP when any one condition fails, and a kind when the audit isn't enough."""
import copy
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "mapping"))
import reusegate as G

GOOD = {"kind": "C4>R4", "class": "k", "src": [20, 10], "dst": [21, 10], "certified_into": True,
        "measured": [{"pos": p, "bits": "d1", "runs": 2, "flag": False} for p in "abc"],
        "own": {"verdict": "agree", "builds": [["d1", ["c1"]], ["d2", ["c2"]]]}}
assert G.refuse(GOOD) is None


def but(**kw):
    r = copy.deepcopy(GOOD)
    r.update(kw)
    return r


def meas(i, **kw):
    r = copy.deepcopy(GOOD)
    r["measured"][i].update(kw)
    return r


def own(builds, verdict="agree"):
    return but(own={"verdict": verdict, "builds": builds})


BAD = {"another kind": but(kind="R4>C4"), "rim": but(dst=[37, 10]), "low row": but(src=[20, 1]), "hole": but(src=[10, 14]),
       "flag": meas(0, flag=True), "one run": meas(1, runs=1), "no answer": meas(2, bits=None), "differs": meas(2, bits="d2"), "same position twice": meas(2, pos="a"),
       "two positions": but(measured=GOOD["measured"][:2]), "rejected": own(GOOD["own"]["builds"], "predicted bit off"), "undecidable": own(GOOD["own"]["builds"], "undecidable"),
       "one build": own([["d1", ["c1"]]]), "same driver": own([["d1", ["c1"]], ["d1", ["c2"]]]), "shared continuation": own([["d1", ["c1", "c3"]], ["d2", ["c2", "c3"]]]),
       "no continuation known": own([["d1", []], ["d2", ["c2"]]]), "driver not known": own([[None, ["c1"]], ["d2", ["c2"]]]), "no certified way in": but(certified_into=False), "unknown way in": but(certified_into=None)}
for name, r in BAD.items():
    assert G.refuse(r), name
for k in GOOD:                                            # a missing field refuses (the class name is only reported)
    r = copy.deepcopy(GOOD)
    del r[k]
    assert G.refuse(r) or k == "class", k
for k in ("pos", "bits", "runs", "flag"):
    r = copy.deepcopy(GOOD)
    del r["measured"][0][k]
    assert G.refuse(r), k
assert G.refuse(own([["d1", ["c1"]]] * 3)) is None        # three builds need no more

passed = {f"p{i}": GOOD for i in range(1000)}
audit = {f"p{i}": {"kind": "C4>R4", "class": f"k{i % 90}", "groups": [G.GROUPS[i % 3]], "how": "probe" if i % 2 else "design", "outcome": "equal", "own_bits": True} for i in range(330)}


def verdict(a, p=passed):
    return G.release(p, a)["C4>R4"]


assert verdict(audit)[0], verdict(audit)
assert not G.release(passed, audit)["R4>R4"][0]           # another kind gets nothing from it
for o in ("more", "missing", "other", None):
    assert "STOP" in verdict({**audit, "p0": {**audit["p0"], "outcome": o}})[1], o
assert "STOP" in verdict({**audit, "zz": {**audit["p0"], "outcome": "more"}})[1]      # wrong counts even where the rule had refused it
assert not verdict({**audit, "zz": audit["p0"]})[0]
assert not verdict({})[0]
assert not verdict({p: e for p, e in audit.items() if int(p[1:]) < 299})[0]            # 299 checks: bound 10.03
assert not verdict({p: {**e, "own_bits": False} if e["how"] == "design" else e for p, e in audit.items()})[0]
assert not verdict({p: {**e, "groups": ["shape"]} for p, e in audit.items()})[0]
assert not verdict(audit, {f"p{i}": GOOD for i in range(14300)})[0]                    # the round's size needs about 4,300
print(f"PASS: {len(BAD)} failing conditions, missing fields and the audit's limits")
