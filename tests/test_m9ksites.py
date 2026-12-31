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
dw = [f"LI|{ln}|{i}|{par}" for ln in range(44) for i in (1, 3) for par in (0, 1)]         # every line reaches every LE
bufs = {f"9x512,{b},{b}": 0 for b in range(9)}


def missing(e=entry, p=ports, f=fabric):
    return M.build(e, p, bufs, f, dw)[S]["missing"]


check("the complete site is ready", missing() == [], missing())
check("an output wire that reaches no LAB: that bit is missing",
      missing(f=fabric - {"R4_X14_Y6_N0_I4->LOCAL_INTERCONNECT_X15_Y6_N0_I4"}) == ["q4"])
check("... a block's own line doesn't count as a LAB",
      missing(f=fabric - {"R4_X14_Y6_N0_I4->LOCAL_INTERCONNECT_X15_Y6_N0_I4"} | {"R4_X14_Y6_N0_I4->LOCAL_INTERCONNECT_X25_Y6_N0_I4"}) == ["q4"])
near = lambda f, e=entry: M.build(e, ports, bufs, f, dw)[S]["near"]  # noqa: E731
check("a bit read in one LAB only: that LAB", near(fabric)[7] == [[15, 6]], near(fabric))
far = fabric - {"R4_X14_Y6_N0_I7->LOCAL_INTERCONNECT_X15_Y6_N0_I7"} | {"R4_X14_Y6_N0_I7->C4_X2_Y6_N0_I0", "C4_X2_Y6_N0_I0->LOCAL_INTERCONNECT_X2_Y9_N0_I0"}
check("... through more wires too (X13_Y14's q7)", near(far)[7] == [[2, 9]], near(far))
many = fabric | {f"R4_X14_Y6_N0_I7->LOCAL_INTERCONNECT_X{x}_Y{y}_N0_I7" for x in range(14, 24) for y in range(1, 9)}
check("a bit read in many LABs: no list", 7 not in near(many) and 6 in near(many), near(many))
two = far | {f"C4_X2_Y6_N0_I0->LOCAL_INTERCONNECT_X2_Y{y}_N0_I0" for y in (7, 8, 10)} | {"C4_X2_Y6_N0_I0->C4_X2_Y10_N0_I0", "C4_X2_Y10_N0_I0->LOCAL_INTERCONNECT_X2_Y13_N0_I0"}
check("a bit read in a few LABs: the nearest ones", near(two)[7] == [[2, y] for y in (7, 8, 9, 10)], near(two)[7])
half = [k for k in dw if not k.startswith("LI|7|") or k.endswith("|0")]
r = M.build(entry, ports, bufs, fabric, half)[S]
check("a line that reaches the even LEs only: those LEs, not the LAB (line 14, 31 Dec)", r["near"][7] == [[15, 6, n] for n in range(0, 16, 2)]
      and r["near"][6] == [[15, 6]], (r["near"][7], r["near"][6]))
both = fabric | {"R4_X14_Y6_N0_I7->LOCAL_INTERCONNECT_X15_Y6_N0_I20"}
r = M.build(entry, ports, bufs, both, half)[S]["near"][7]
check("... with a second line that reaches all: the whole LAB", r == [[15, 6]], r)
real = json.load(open(os.path.join(HERE, "out", "limux_dw.json")))
r = M.line_les(real)
check("the real table: line 14 reaches the even LEs, line 18 all but LE13 / LE15", r[14] == set(range(0, 16, 2)) and r[18] == set(range(16)) - {13, 15}, r[14])
src_ = lambda f: M.build(entry, ports, bufs, f, dw)[S]["from"]  # noqa: E731
check("an address bit one LE can drive: that LE", src_(fabric)[4] == [[10, 6, 2]], src_(fabric))
via = fabric | {"R4_X8_Y6_N0_I0->R4_X12_Y6_N0_I4", "LE_BUFFER_X7_Y6_N0_I9->R4_X8_Y6_N0_I0", "LE_BUFFER_X7_Y6_N0_I27->R4_X8_Y6_N0_I0"}
check("... and one through another wire, but not LE13", src_(via)[4] == [[7, 6, 4], [10, 6, 2]], src_(via)[4])
wide = fabric | {f"LE_BUFFER_X{x}_Y6_N0_I9->R4_X12_Y6_N0_I4" for x in range(14, 34)}
check("... but the LEs that can drive it are listed", len(M.build(entry, ports, bufs, wide, dw)[S]["drive"]) == 21, M.build(entry, ports, bufs, wide, dw)[S]["drive"])
check("an address bit driven from many LABs: no list", 4 not in src_(wide), src_(wide).get(4))
check("an address wire no LE output reaches: missing", missing(f=fabric - {"LE_BUFFER_X10_Y6_N0_I2->R4_X12_Y6_N0_I2"}) == ["address"])
p = copy.deepcopy(ports)
p["p3"]["logical codes"] = ["9x512,3,2"]
check("two address bits with only the same line: missing", missing(p=p) == ["address"])
p = copy.deepcopy(ports)
p["x"] = {"verdict": "in", "code": [[9, -1]], "logical codes": ["9x512,3,5"]}
p["y"] = {"verdict": "thin", "code": [[9, -1], [9, -2]], "logical codes": ["9x512,3,6"]}
check("one-cell port codes and those not 'in' aren't offered", list(M.build(entry, p, bufs, fabric, dw)[S]["ports"][3]) == [3])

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
