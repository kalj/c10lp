#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The guarded source wires (#56, #84; Kepler, 1 January 2027).  At 200 wires a probe read a far bit as the driver's, and no PIP (switch) that drives
the wire is certified.  When one becomes certified, its feature bits must contain that bit.  The bits stay on benny (results/us-master/guard/guard.py), so
this test does the part that needs none: every certified PIP onto a guarded wire must be listed in docs/goal_d/guard_wires.json under "ok", with the
commit of the guard's run.  Looks at the strict table as built, and at the entries that are off by default."""
import json
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(HERE)


def missing(pips, wires, ok):
    return sorted(h for h in pips if h.split("->")[1] in wires and h not in ok)


g = json.load(open("docs/goal_d/guard_wires.json"))
wires, ok = set(g["wires"]), g["ok"]
strict = [h for h in json.load(open("out/strict_switches_goald.json")) if "->" in h]
off = [h for h in json.load(open("out/entry56_codes.json")) if not h.startswith("_")]
w = sorted(wires)[0]
checks = {
    f"no certified PIP onto a guarded wire without the guard's ok ({len(strict)} PIPs, {len(wires)} wires)": not missing(strict, wires, ok),
    f"nor in #56's entry ({len(off)} PIPs)": not missing(off, wires, ok),
    "control: a driver onto a guarded wire is found": missing(strict + [f"X->{w}"], wires, ok) == [f"X->{w}"],
    "control: with the guard's ok it passes": not missing([f"X->{w}"], wires, {f"X->{w}": "control"}),
    "the lists are not empty": len(wires) >= 200 and len(strict) > 600000 and len(off) > 13000}
for k, v in checks.items():
    print("ok:  " if v else "FAIL:", k)
for h in missing(strict + off, wires, ok)[:10]:
    print("      run the guard on benny for", h)
print("PASS" if all(checks.values()) else "FAIL")
sys.exit(not all(checks.values()))
