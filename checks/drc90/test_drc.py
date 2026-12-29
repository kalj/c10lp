#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Seeded-fault controls for drc.py (#90): the committed example passes clean, and each deliberate fault seeded into
it is flagged by the rule meant for it.  A rule with no control that fires is not counted as a rule."""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import drc  # noqa: E402

base = open(os.path.join(HERE, "..", "..", "docs", "fasm_example_cnt_en.fasm")).read()
ok = True


def rules(t):
    return {f["rule"].split()[0] for f in drc.check(t) if f["severity"] == "E"}, \
           {f["rule"].split()[0] for f in drc.check(t) if f["severity"] == "W"}


def expect(name, text, rule, warn=False):
    global ok
    e, w = rules(text)
    got = w if warn else e
    if rule not in got:
        print(f"FAIL: control '{name}': {rule} not raised (errors {sorted(e)}, warnings {sorted(w)})")
        ok = False
    else:
        print(f"ok: control '{name}': {rule}")


e, w = rules(base)
if e or w:
    print(f"FAIL: the clean example has findings: {sorted(e)} {sorted(w)}")
    ok = False
else:
    print("ok: the clean example: 0 errors, 0 warnings")

lines = base.splitlines()
pip = next(l for l in lines if re.match(r"^R4_\S+\.LE_BUFFER_", l))
dest, src = pip.split(".")
# 1. a deliberate double driver on a routing wire, and on a LUT input
expect("second driver on a routing wire", base + f"\n{dest}.C4_X1_Y1_N0_I0\nC4_X1_Y1_N0_I0.LE_BUFFER_X6_Y9_N0_I0\n", "E1")
port = next(l for l in lines if ".DATAD.LOCAL_INTERCONNECT_" in l)
expect("second source on a LUT input", base + "\n" + port.rsplit(".", 1)[0] + ".LOCAL_INTERCONNECT_X1_Y1_N0_I0\n", "E1")
# 2. a used LUT input left undriven: remove the line that drives one the function depends on
p_, les, _, _ = drc.parse(base)
victim = None
for (x, y, n), le in sorted(les.items()):
    for k in range(4):
        prt = drc.PORT[le["perm"][k]]
        if "init" in le and drc.depends(le["init"], k) and le["ports"].get(prt):
            victim = f"LAB_X{x}_Y{y}.LE{n}.{prt}."
            break
    if victim:
        break
expect("a used LUT input left undriven", "\n".join(l for l in lines if not l.startswith(victim)), "E5")
# 3. a wire read with nothing driving it: remove every PIP into a routing wire that is read
mid = next(l.split(".")[0] for l in lines if re.match(r"^(R4|C4)_\S+\.LE_BUFFER_", l)
           and any(m.endswith("." + l.split(".")[0]) for m in lines))
expect("a read wire with its driver removed", "\n".join(l for l in lines if not l.startswith(mid + ".")), "E2")
# 4. a routing loop with no driver feeding a LUT input
expect("a loop with no driver", "\n".join(l for l in lines if not l.startswith(mid + "."))
       + f"\n{mid}.R4_X1_Y1_N0_I1\nR4_X1_Y1_N0_I1.{mid}\n", "E2")
# 5. an output select pointing at an unused LE: read the output of an LE that has nothing
expect("output of an empty LE read", base + "\nC4_X1_Y1_N0_I3.LE_BUFFER_X30_Y20_N0_I4\n", "E4")
expect("output select on an empty LE", base + "\nLAB_X30_Y20.LE4.OSEL.DIRECT_LINE\n", "E4")
# 6. a driver as a destination
expect("a PIP into an LE output", base + f"\n{src}.{dest}\n", "E3")
# 7. register without a clock; control without a control mux
expect("register in a LAB with no clock", base + "\nLAB_X30_Y20.LE4.LUT.INIT[15:0] = 16'h0000\n"
       "LAB_X30_Y20.LE4.LUT.PERM[7:0] = 8'b11100100\nLAB_X30_Y20.LE4.FFPAIR\n", "E6")
expect("enable with no control mux source", "\n".join(l for l in lines if not l.startswith("LAB_CONTROL_MUX_")), "E7")
# 8. feedback without a register; feedback and a second source on DATAC
fb = next(l for l in lines if l.endswith(".FEEDBACK"))
le_ = fb.rsplit(".", 1)[0]
expect("feedback without a register", "\n".join(l for l in lines if l != le_ + ".FFPAIR"), "E5")
expect("feedback plus a source on DATAC", base + f"\n{le_}.DATAC.LOCAL_INTERCONNECT_X1_Y1_N0_I0\n", "E1")
# 8b. carry chains (A4, E9): a start + one carry LE is clean; the carry LE without its start, a second-path select
#     outside the LE's pair, and a chain across an unlisted boundary are flagged
ch = ("\nLAB_X30_Y20.LE4.LUT.INIT[15:0] = 16'h33CC\nLAB_X30_Y20.LE4.LUT.PERM[7:0] = 8'b11100100\nLAB_X30_Y20.LE4.USED\n"
      "LAB_X30_Y20.LE4.DATAA.LOCAL_INTERCONNECT_X6_Y9_N0_I19\n"
      "LAB_X30_Y20.LE6.LUT.INIT[15:0] = 16'h6666\nLAB_X30_Y20.LE6.LUT.PERM[7:0] = 8'b11100100\nLAB_X30_Y20.LE6.CIN.CHAIN\n"
      "LAB_X30_Y20.LE6.DATAA.LOCAL_INTERCONNECT_X6_Y9_N0_I19\n")
e_, w_ = rules(base + ch)
if e_:
    print(f"FAIL: a clean two-LE chain has errors: {sorted(e_)}: {[f for f in drc.check(base + ch) if f['severity'] == 'E'][:2]}")
    ok = False
else:
    print("ok: a clean two-LE carry chain: 0 errors (the start's unconnected d is accepted)")
expect("a carry LE whose predecessor is empty", base + "\n".join(l for l in ch.splitlines() if ".LE4." not in l) + "\n", "E9")
expect("a second-path select outside the LE's pair", base + "\nLAB_X6_Y9.LE6.OSEL.SECOND_PATH2\n", "E3")
expect("a chain across an unlisted boundary", base + ch.replace("X30_Y20.LE4", "X30_Y99.LE30").replace("X30_Y20.LE6", "X30_Y98.LE0"), "E9")
# 9. unknown feature and raw bit: refused
expect("an unknown feature", base + "\nLAB_X6_Y9.LE6.SOMETHING_NEW\n", "E8")
expect("a raw bit", base + "\nRAW.SET_F100_B10_P3\n", "E8")
# --raw-apart: a raw bit is counted apart, the other rules still fire, and the file is still not clean
fr = drc.check(base + "\nRAW.CLEAR_F100_B10_P3\n" + f"{dest}.C4_X1_Y1_N0_I0\nC4_X1_Y1_N0_I0.LE_BUFFER_X6_Y9_N0_I0\n", raw_apart=True)
if not (any(x["severity"] == "R" for x in fr) and any(x["rule"].startswith("E1") for x in fr)
        and not any(x["rule"].startswith("E8") for x in fr)):
    print("FAIL: control '--raw-apart': expected a raw bit apart, E1 raised, no E8")
    ok = False
else:
    print("ok: control '--raw-apart': the raw bit apart, the double driver still raised")
# warnings
expect("a stub", base + "\nC4_X1_Y1_N0_I5.LE_BUFFER_X6_Y9_N0_I0\n", "W2", warn=True)
un = next(l for l in lines if ".DATAA.LOCAL_INTERCONNECT_" in l).rsplit(".", 2)[0]
expect("a source on an input the function ignores", "\n".join(
    (l.split("=")[0] + "= 16'h0000") if l.startswith(un + ".LUT.INIT") else l for l in lines), "W1", warn=True)
print("PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)
