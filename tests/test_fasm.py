#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#73: a feature list encodes to a bitstream and decodes back (byte-exact round trip, the features recovered); certify
refuses a raw bit line and a changed periphery (Kepler's conditions 2 and 3, on a small synthetic list)."""
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping", "nextpnr")]
import c10lp_fasm as fasm  # noqa: E402

feats = ["LUT 10 10 0 34952 0 1 2 3", "LEUSED 10 10 0", "LUT 12 6 4 61166 0 1 2 3", "LEUSED 12 6 4", "BASELINE_OWN"]
per = [f"PERIPH {k} {p} {b} {v}" for k, p, b, v in fasm._e2()]
text = "\n".join([fasm.HEADER] + feats + per) + "\n"
rbf = fasm.fasm2bits(text)
eq, counts, diff = fasm.roundtrip(rbf)
dec, _ = fasm.bits2fasm(rbf)
got = {ln for ln in dec.splitlines() if ln.split() and ln.split()[0] in ("LUT", "LEUSED", "BASELINE_OWN")}
ok = eq and set(feats) <= got and counts.get("SET", 0) == 0 and counts.get("CLEAR", 0) == 0
print(f"round trip byte-exact {eq}, features recovered {len(set(feats) & got)}/{len(feats)}, raw lines "
      f"{counts.get('SET', 0)} + {counts.get('CLEAR', 0)}")
r1 = fasm.certify_fasm(text + "SET 300 100 3\n")
r2 = fasm.certify_fasm(text.replace(per[0], "PERIPH 2 156 0 1"))
r0 = fasm.certify_fasm(text)
z = sorted(fasm._zown())[0]
r3 = fasm.certify_fasm(text + f"UNCLEAR {z[0]} {z[1]} {z[2]}\n")             # Kepler #73 item 1
r4 = fasm.certify_fasm(text + "LUT 10 10 0 1 0 1 2 3\n")                      # two LUT lines for one LE
r5 = fasm.certify_fasm(text + "LEUSED 3 15 0\n")                              # an LE in the hole
r6 = fasm.certify_fasm(text.replace(fasm.HEADER, fasm.HEADER + "\nCFG fast"))  # an unknown configuration
neg = {"raw bit": r1, "changed periphery": r2, "UNCLEAR": r3, "two LUTs on one LE": r4, "LE in the hole": r5, "unknown CFG": r6}
ok = ok and r0["certified"] and r0["config"] == "default" and not any(r["certified"] for r in neg.values())
print(f"certify: clean {r0['certified']}; refused: " + ", ".join(f"{k} {not r['certified']}" for k, r in neg.items()))
print("PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)
