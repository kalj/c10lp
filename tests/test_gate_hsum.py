#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#101: the gate's header check for a certified file without a reference build (gate.header_by_formula).
  1. the flow's own certified example files pass, and LAST_HEADER_NOTE says how;
  2. controls: a wrong stored sum fails; a file that sets a periphery bit no Quartus build has set fails, even with its
     sum recomputed by the formula (the periphery weights are a fit); an uncertified changed file without a reference
     build is still refused (gate.check, certified=False)."""
import glob
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping")]
import gate  # noqa: E402
import hsum  # noqa: E402
import lutpatch  # noqa: E402
import periph  # noqa: E402
import rbfgeom  # noqa: E402

files = sorted(glob.glob(os.path.join(HERE, "out", "ypnr_cnt*.rbf")))
if not files or not os.path.exists(os.path.join(HERE, "out", "hsum_periphery_exercised.json")):
    print("SKIP: no example files / exercised-periphery list here"); sys.exit(0)
ok = True
for f in files:
    b = open(f, "rb").read(); g = rbfgeom.infer(b)
    e = gate.header_by_formula(b, g)
    if e or "computed from the file's bits" not in gate.LAST_HEADER_NOTE:
        print("FAIL:", os.path.basename(f), e); ok = False
b = bytearray(open(files[0], "rb").read()); g = rbfgeom.infer(b)
w = bytearray(b); lutpatch.set_header_sum(w, (lutpatch.header_sum(b) + 1) % (1 << 32), cross_check=False)
if not gate.header_by_formula(bytes(w), g):
    print("FAIL: a wrong stored sum passed"); ok = False
ex = gate._periph_exercised()
k, p, bit = next((k, p, bit) for k in range(3, 30) for p in range(20, 200) for bit in range(8) if (k, p, bit) not in ex)
x = bytearray(b); periph.set_bit(x, g, k, p, bit, 1)
lutpatch.set_header_sum(x, hsum.computed(x), cross_check=False)
if not any("no Quartus build has validated" in e for e in gate.header_by_formula(bytes(x), g)):
    print("FAIL: an unexercised periphery bit passed"); ok = False
base = open(os.path.join(HERE, "out", "lo_quartus_0000.rbf"), "rb").read()
if not any("reference build" in e for e in gate.check(base, bytes(b), [], certified=False)):
    print("FAIL: an uncertified changed file without a reference passed the header check"); ok = False
print(f"{len(files)} example files", "PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)
