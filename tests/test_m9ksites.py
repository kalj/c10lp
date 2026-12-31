#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#106: mapping/m9ksites.py, what a strict ROM may use at a site: on a small made-up fabric each condition is broken in
turn; with out/m9k_strict.json here, every switch it lists is in the M9K entry."""
import copy
import json
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping")]
import m9ksites as M  # noqa: E402

ok = True


def check(name, cond, info=""):
    global ok
    ok &= bool(cond)
    print(("ok:   " if cond else "FAIL: ") + name + ("" if cond else f"  {info}"))


S = "X13_Y6"
entry = {f"R4_X12_Y6_N0_I{k}->LOCAL_INTERCONNECT_{S}_N0_I{k}" for k in range(9)}
entry |= {f"M4K_BUFFER_{S}_N0_I{b}->R4_X14_Y6_N0_I{b}" for b in range(9)}
fabric = {f"LE_BUFFER_X10_Y6_N0_I{k}->R4_X12_Y6_N0_I{k}" for k in range(9)}
fabric |= {f"R4_X14_Y6_N0_I{b}->LOCAL_INTERCONNECT_X15_Y6_N0_I{b}" for b in range(9)}
ports = {f"p{k}": {"verdict": "in", "code": [[k, -1], [k, -2]], "logical codes": [f"9x512,{k},{k}", f"9x1024,{k},{k}"]} for k in range(9)}
bufs = {f"9x512,{b},{b}": 0 for b in range(9)}


def missing(e=entry, p=ports, f=fabric):
    return M.build(e, p, bufs, f)[S]["missing"]


check("the complete site is ready", missing() == [], missing())
check("an output wire that reaches no LAB: that bit is missing",
      missing(f=fabric - {"R4_X14_Y6_N0_I4->LOCAL_INTERCONNECT_X15_Y6_N0_I4"}) == ["q4"])
check("... a block's own line doesn't count as a LAB",
      missing(f=fabric - {"R4_X14_Y6_N0_I4->LOCAL_INTERCONNECT_X15_Y6_N0_I4"} | {"R4_X14_Y6_N0_I4->LOCAL_INTERCONNECT_X25_Y6_N0_I4"}) == ["q4"])
check("an address wire no LE output reaches: missing", missing(f=fabric - {"LE_BUFFER_X10_Y6_N0_I2->R4_X12_Y6_N0_I2"}) == ["address"])
p = copy.deepcopy(ports)
p["p3"]["logical codes"] = ["9x512,3,2"]
check("two address bits with only the same line: missing", missing(p=p) == ["address"])
p = copy.deepcopy(ports)
p["x"] = {"verdict": "in", "code": [[9, -1]], "logical codes": ["9x512,3,5"]}
p["y"] = {"verdict": "thin", "code": [[9, -1], [9, -2]], "logical codes": ["9x512,3,6"]}
check("one-cell port codes and those not 'in' aren't offered", list(M.build(entry, p, bufs, fabric)[S]["ports"][3]) == [3])

S = "X13_Y28"
move = lambda hs: {h.replace("X13_Y6", S) for h in hs}  # noqa: E731
check("a site whose clock comes in another way: missing", missing(e=move(entry)) == ["clock"], missing(e=move(entry)))

f = os.path.join(HERE, "out", "m9k_strict.json")
e = os.path.join(HERE, "out", "entry106_codes.json")
if os.path.exists(f) and os.path.exists(e):
    d, have = json.load(open(f))["sites"], set(json.load(open(e)))
    hops = [f"{u}->LOCAL_INTERCONNECT_{s}_N0_I{ln}" for s, x in d.items() for ln, us in x["lines"].items() for u in us]
    hops += [f"M4K_BUFFER_{s}_N0_I{b}->{v}" for s, x in d.items() for b, vs in x["outputs"].values() for v in vs]
    check(f"all {len(hops)} switches of {len(d)} sites are in the entry", hops and not set(hops) - have, list(set(hops) - have)[:2])
else:
    print("skipped: out/m9k_strict.json not here (nothing released)")
print("PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)
