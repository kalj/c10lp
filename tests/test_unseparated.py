#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#74 (Kepler, 2026-12-31): the switches u->v of tests/unseparated_switches.json were only ever seen together with one onward
switch v->w, so a cell of v->w in their code would go unnoticed.  That can't give a wrong file while v leads nowhere else.
This fails when the built strict table, or an entry's list (out/entry*_keys.json, also with its flag off), gives v another
way out: then u->v must first be seen without v->w."""
import glob
import json
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def gains(pairs: dict, hops) -> list:
    """The hops that give a wire of `pairs` {u->v: [v->w, ...]} a way out that isn't listed."""
    known = {}
    for h, onward in pairs.items():
        known.setdefault(h.split("->")[1], set()).update(onward)
    return sorted(h for h in hops if "->" in h and h.split("->")[0] in known and h not in known[h.split("->")[0]])


pairs = json.load(open(os.path.join(HERE, "tests", "unseparated_switches.json")))["switches"]
ok = True


def check(what, cond, detail=""):
    global ok
    ok &= bool(cond)
    print(("ok:   " if cond else "FAIL: ") + what, "" if cond else detail)


h, onward = next(iter(pairs.items()))
v = h.split("->")[1]
check("control: a second way out is found", gains(pairs, [*onward, v + "->C4_X40_Y1_N0_I0"]) == [v + "->C4_X40_Y1_N0_I0"])
check("control: the listed one alone isn't reported", gains(pairs, [*onward, h]) == [])
strict = 0
for f in [os.path.join(HERE, "out", "strict_switches_goald.json"), *sorted(glob.glob(os.path.join(HERE, "out", "entry*_keys.json")))]:
    if not os.path.exists(f):
        print("skip:", os.path.relpath(f, HERE), "not built")
        continue
    d = json.load(open(f))
    hops = d["heldout"] if isinstance(d, dict) and "heldout" in d else d
    n = sum("->" in x for x in hops)
    strict += n * f.endswith("strict_switches_goald.json")
    check(f"{os.path.relpath(f, HERE)}: no second way out ({n} switches)", not gains(pairs, hops), gains(pairs, hops)[:9])
check("the built strict table was read", strict > 500000, f"{strict} switches: build it (C10LP_GOALD=1 python3 flow/sdecode.py build)")
print("PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)
