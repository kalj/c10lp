#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#73 v2 (FASM syntax), Kepler's conditions: (1) PIP names map one to one: every PIP of the strict table written as
<dest>.<src> and read back gives the same (u, v), no two PIPs share a name; (2)/(3) the negative controls refused in v2
syntax as in v1, plus a LUT INIT given twice; an unknown prefix refused; (4) a v2 list gives the same bits as v1."""
import json
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping", "nextpnr")]
import c10lp_fasm as fasm  # noqa: E402
import fasmv2  # noqa: E402

ok = True
# the largest strict table present (Kepler on #73: goal D's names matter most; measured 2026-12-26 on all three: goal C
# 196,462, goal D 560,944, goal D with #71 and #78 on 580,794, each one to one)
_t = [os.path.join(HERE, "out", f) for f in ("strict_switches_goald.json", "strict_switches.json")]
sw = json.load(open(next(f for f in _t if os.path.exists(f))))
names = {}
for h in sw:
    u, v = h.split("->")
    nm = fasmv2.feature_lines(("PIP", u, v))[0]
    back = fasmv2.to_v1(nm).splitlines()[-1].split()
    if back != ["PIP", u, v] or nm in names:
        ok = False
        print("bijection broken:", h, nm, back)
        break
    names[nm] = h
print(f"PIP names: {len(names)} distinct for {len(sw)} PIPs, all read back -> {'PASS' if ok else 'FAIL'}")

feats = ["LUT 10 10 0 34952 0 1 2 3", "LEUSED 10 10 0", "BASELINE_OWN"]
per = [f"PERIPH {k} {p} {b} {v}" for k, p, b, v in fasm._e2()]
v1 = "\n".join([fasm.HEADER] + feats + per) + "\n"
v2 = fasmv2.to_v2(v1)
same = fasm.fasm2bits(v1) == fasm.fasm2bits(fasmv2.to_v1(v2))
print(f"v2 gives the same bits as v1: {same}")
ok &= same


def refused(text):
    try:
        return not fasm.certify_fasm(fasmv2.to_v1(text))["certified"]
    except ValueError:
        return True                                      # not readable = refused


z = sorted(fasm._zown())[0]
neg = {"raw SET": v2 + "RAW.SET_F300_B100_P3\n",
       "UNCLEAR": v2 + f"RAW.UNCLEAR_F{z[0]}_B{z[1]}_P{z[2]}\n",
       "changed periphery": v2.replace(fasmv2.to_v2(v1).splitlines()[-1], "PERIPH.F2_B156_P0 = 1'b1"),
       "two LUT INITs on one LE": v2 + "LAB_X10_Y10.LE0.LUT.INIT[15:0] = 16'h0001\n",
       "LE in the hole": v2 + "LAB_X3_Y15.LE0.USED\n",
       "unknown CFG": v2 + "CFG.FAST\n",
       "unknown prefix": v2 + "MAGIC.BITS\n",
       "bits in an annotation only": v2.replace("LAB_X10_Y10.LE0.USED", "{ LAB_X10_Y10.LE0.USED }")}
r0 = fasm.certify_fasm(fasmv2.to_v1(v2))["certified"]
res = {k: refused(t) for k, t in neg.items()}
print(f"clean list certified: {r0}; refused: {res}")
# an annotation must not carry bits: the annotated USED line is dropped, so the list no longer equals the clean one's bits
ok &= r0 and all(v for k, v in res.items() if k != "bits in an annotation only")
ann = fasm.fasm2bits(fasmv2.to_v1(neg["bits in an annotation only"])) != fasm.fasm2bits(fasmv2.to_v1(v2))
print(f"a feature inside an annotation carries no bits: {ann}")
ok &= ann
print("PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)
