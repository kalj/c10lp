#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#84: reused PIPs are entered only after a passed audit, certified only with exactly their bits and by full name, and the entry can't be used without its record."""
import copy
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping", "nextpnr")]
os.environ["C10LP_GOALD"] = "1"
os.environ.pop("C10LP_ENTRY84", None)
import reuseentry as E  # noqa: E402
import switchmodel as S  # noqa: E402


def stops(f, *a, say=""):
    try:
        f(*a)
    except SystemExit as e:
        return say in str(e)
    return False


NONE = (set(), set(), set())
W = [f"R4_X{9 + i}_Y9_N0_I{i}" for i in range(4)]
REC = {"gap": 40, "other_shape": False, "certified_into": True,
       "own": {"verdict": "agree", "builds": [{"build": "b1", "driver": W[0], "on": [W[1]]}, {"build": "b2", "driver": W[2], "on": [W[3]]}]},
       "measured": [{"pip": f"C4_X{x}_Y9_N0_I99->R4_X{x + 1}_Y10_N0_I2", "gap": 40, "bits": "s", "runs": 2, "flag": False} for x in (14, 23, 30)]}
POOL = [f"C4_X{x}_Y{y}_N0_I{i}->R4_X{x}_Y{y}_N0_I{i}" for x in range(20, 35) for y in range(3, 27) for i in range(2)][:600]
rec = {p: {**copy.deepcopy(REC), "class": f"k{i % 60}"} for i, p in enumerate(POOL)}
rec["C4_X9_Y15_N0_I1->R4_X9_Y15_N0_I1"] = {**REC, "class": "k1"}                       # by the hole: the filter refuses it
bits = {p: [[100 + i % 50, 7, 3], [100 + i % 50, 9, 1]] for i, p in enumerate(POOL)}
audit = {p: {"how": "probe", "outcome": "equal"} for p in POOL[:250]}
audit[POOL[250]] = {"how": "probe", "outcome": "unanswered"}
run = lambda a=audit, b=bits, s={}, d=None: E.choose(rec, a, list(a) if d is None else d, b, s, NONE)
new, kinds, n = run()
assert list(kinds) == ["C4>R4"] and len(new) == 599 and POOL[250] not in new and n["no answer in the audit"] == 1, n
assert stops(run, {**audit, POOL[0]: {"how": "probe", "outcome": "more"}}, say="releases nothing")
assert stops(run, dict(list(audit.items())[:150]), say="releases nothing") and stops(run, audit, bits, {}, [*audit, POOL[400]], say="releases nothing")
assert stops(run, audit, {p: b for p, b in bits.items() if p != POOL[5]}, say="no bits") and stops(run, audit, {**bits, POOL[5]: [[100, 0, 3]]}, say="byte 0")
assert stops(run, audit, bits, {POOL[5]: [[1, 2, 3]]}, say="other bits") and POOL[5] not in run(s={POOL[5]: bits[POOL[5]][::-1]})[0]

with tempfile.TemporaryDirectory() as d:                                               # the record: missing, without an audit, for other files
    w = lambda f, x: json.dump(x, open(os.path.join(d, f), "w"))
    chk = lambda: (S.guard_entry.cache_clear(), S.guard_entry("entry84", d))
    assert stops(chk, say="missing")
    w("entry84_codes.json", new), w("entry84_keys.json", {"keys": {}, "reused": new})
    files = {f: E.sha(os.path.join(d, f)) for f in ("entry84_codes.json", "entry84_keys.json")}
    w("entry84_base.json", {"files": files})
    assert stops(chk, say="no audit")
    w("entry84_base.json", {"files": files, "audit": {"released": kinds}})
    chk()
    w("entry84_codes.json", {**new, POOL[250]: [[1, 2, 3]]})
    assert stops(chk, say="isn't the reviewed file")
S.guard_entry.cache_clear()

import tablefp  # noqa: E402
if not os.path.exists(os.path.join(HERE, "out", "entry84_codes.json")):                # before the release: off, and it can't be switched on
    assert tablefp.REUSE_DEFAULT == "0" and "entry84" not in S.entries() and "C10LP_ENTRY84" not in tablefp.settings()
    os.environ["C10LP_ENTRY84"] = "1"
    assert stops(S.entries, say="files are missing")
    del os.environ["C10LP_ENTRY84"]

if os.path.exists(os.path.join(HERE, "out", "strict_switches_goald.json")):            # the certifier's tier
    import certify
    st = certify.Strict(S.Model())
    a, b = [tuple(c) for c in bits[POOL[5]]], "C4_X23_Y9_N0_I14->R4_X23_Y9_N0_I999".split("->")
    assert st.status(*b, cells=a).startswith("not")                                    # unknown to every table
    st.reused = {"->".join(b): [list(c) for c in a]}
    assert st.status(*b, cells=a).startswith("reused from its class"), st.status(*b, cells=a)
    for c in (a[:1], a + [(1, 2, 3)], [a[0], (a[1][0], a[1][1], 2)], []):              # a bit short, one too many, another one, none
        assert st.status(*b, cells=c).startswith("not"), c
    assert st.status(b[0], "R4_X23_Y9_N0_I998", cells=a).startswith("not")             # another PIP gets nothing from it
print("PASS: the entry needs a passed audit, its record and exactly its bits")
