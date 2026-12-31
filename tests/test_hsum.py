#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#101: the header sum from the file's own bits (lib/hsum.py).
  1. Quartus builds (the baseline and a sample of the local corpus, if present) and the flow's own example files: the
     stored sum equals the computed one;
  2. controls: one flipped core bit, one flipped periphery bit (in all 4 copies) and a wrong stored sum are each caught.
(The whole corpus, 40,055 / 40,055, was checked on 2026-12-28; this test keeps a fast sample.)"""
import glob
import os
import random
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping")]
import hsum  # noqa: E402
import lutpatch  # noqa: E402
import periph  # noqa: E402
import rbfgeom  # noqa: E402

ok = True
files = [os.path.join(HERE, "out", "lo_quartus_0000.rbf")] + sorted(glob.glob(os.path.join(HERE, "out", "ypnr_*.rbf")))[:5]
try:
    import classsolve as CS
    corpus = sorted(glob.glob(os.path.join(CS.CORPUS, "*.rbf")))
    files += random.Random(101).sample(corpus, min(30, len(corpus)))
    roms = [f for f in corpus if "__rom" in os.path.basename(f)]     # M9K contents have a weight of their own (#106)
    files += random.Random(106).sample(roms, min(20, len(roms)))
except Exception:
    pass
files = [f for f in files if os.path.exists(f)]
n = 0
for f in files:
    b = open(f, "rb").read()
    if hsum.check(b):
        print("FAIL:", os.path.basename(f), hsum.check(b)); ok = False
    n += 1
if not n:
    print("SKIP: no RBF files here (the baseline is built locally)")
    sys.exit(0)

b = bytearray(open(files[0], "rb").read())
g = rbfgeom.infer(b)
# M9K contents (#106): a bit at either end of the 256 contents frames counts with m9kpatch's weight, one frame outside with a LAB's
import lutpos  # noqa: E402
import m9kpatch  # noqa: E402
for col, first in m9kpatch.F.items():
    for fr, rule in ((first - 1, lutpos), (first, m9kpatch), (first + 255, m9kpatch), (first + 256, lutpos)):
        for pl in range(8):
            c_ = bytearray(b)
            at = g.preamble + fr * g.frame + 100
            on = c_[at] >> pl & 1
            c_[at] ^= 1 << pl
            if (hsum.computed(bytes(c_)) - hsum.computed(b)) % (1 << 32) != rule.header_weight(fr, 100, pl) * (-1 if on else 1) % (1 << 32):
                print(f"FAIL: column X{col}, frame {fr}, plane {pl}: not {rule.__name__}'s weight")
                ok = False
c1 = bytearray(b); c1[g.preamble + 500 * g.frame + 100] ^= 0x10        # a core bit
c2 = bytearray(b); periph.set_bit(c2, g, 2, 77, 3, 1 - (b[periph._stream_offset(g) + periph.REP * (2 * periph.LOGICAL + 77)] >> 3 & 1))
c3 = bytearray(b); lutpatch.set_header_sum(c3, (lutpatch.header_sum(b) + 1) % (1 << 32), cross_check=False)
for name, c in (("core bit", c1), ("periphery bit", c2), ("stored sum", c3)):
    if not hsum.check(c):
        print("FAIL: control not caught:", name); ok = False
print(f"{n} files" , "PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)
