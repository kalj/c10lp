#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Seeded-fault controls for own_static.py (#77): a small clean table passes; each seeded fault raises its rule."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import own_static as O  # noqa: E402

F = frozenset
clean = []
for x in range(3, 30):                           # one signature at 27 positions, two bits each, plus a second source
    clean.append((f"R4_X{x}_Y5_N0_I3->LOCAL_INTERCONNECT_X{x + 1}_Y5_N0_I7", F({(x * 10, 1, 0), (x * 10, 2, 0)}), True))
    clean.append((f"C4_X{x}_Y4_N0_I1->LOCAL_INTERCONNECT_X{x + 1}_Y5_N0_I7", F({(x * 10, 1, 0), (x * 10, 3, 0)}), True))
ok = True


def expect(name, table, rule, level):
    global ok
    r = O.check(table)
    if not any(e["rule"].startswith(rule) for e in r[level]):
        print(f"FAIL: control '{name}': {rule} not in {level}")
        ok = False
    else:
        print(f"ok: control '{name}': {rule} ({level})")


r = O.check(clean)
if r["errors"] or r["warnings"]:
    print("FAIL: the clean table has findings", r["errors"][:1], r["warnings"][:1])
    ok = False
else:
    print("ok: the clean table: 0 errors, 0 warnings")
expect("a bit claimed by certified PIPs of two muxes",
       clean + [("R4_X9_Y9_N0_I3->C4_X9_Y9_N0_I2", F({(50, 2, 0), (999, 1, 1)}), True)], "S1", "errors")
r = O.check(clean + [("R4_X9_Y9_N0_I3->C4_X9_Y9_N0_I2", F({(50, 2, 0), (999, 1, 1)}), False)])
if r["errors"] or not r["counts"].get("S1 with one certified destination (note)"):
    print("FAIL: control 'shared bit, second claimant not certified': expected a note and no error")
    ok = False
else:
    print("ok: control 'shared bit, second claimant not certified': a note, no error")
expect("two certified sources with one code",
       clean + [("R4_X5_Y5_N0_I9->LOCAL_INTERCONNECT_X6_Y5_N0_I7", F({(50, 1, 0), (50, 2, 0)}), True)], "S2", "errors")
expect("same code, the second not certified",
       clean + [("R4_X5_Y5_N0_I9->LOCAL_INTERCONNECT_X6_Y5_N0_I7", F({(50, 1, 0), (50, 2, 0)}), False)], "S2", "warnings")
odd = [(p, (F(list(b)[:1]) if p.startswith("R4_X12_") else b), c) for p, b, c in clean]
expect("one position with a bit missing", odd, "S4", "warnings")
print("PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)
