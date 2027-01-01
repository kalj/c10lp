#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#106: which buffer a memory block's data is read from (flow/snetlist.py).  1 Jan 2027: our first RAM design took its read data from port A's buffers
(0..8, a ROM's) instead of port B's (18..26); the decompiler made the same mistake, so the file was proven, and only Quartus's build
showed it.  A bit of a ROM comes from buffer k, of a RAM from buffer 18 + k, and from any other buffer it is a problem."""
import os
import pickle
import hashlib
import sys
import tempfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow")]
import snetlist as S  # noqa: E402

RBF = open(os.path.join(HERE, "out", "lo_quartus_0000.rbf"), "rb").read()
ROM = {"words": [0] * 512, "address": {k: None for k in range(9)}, "new ports": []}
RAM = {"kind": "ram", "words": [0] * 512, "pins": {}}
ok = True
for name, block, good in (("ROM", ROM, {k: k for k in range(9)}), ("RAM", RAM, {18 + k: k for k in range(9)})):
    wrong = []
    for buf in range(36):
        # LE X9Y9 N0, input 0 from line 5, driven by the block's buffer
        r = {"switches": [(("used", 9, 9, 0), 1), (("lutin", 9, 9, 0, 0, "LI", 5), 1), (f"M4K_BUFFER_X13_Y9_N0_I{buf}", "LOCAL_INTERCONNECT_X9_Y9_N0_I5")],
             "m9k": {"X13_Y9": block}}
        with tempfile.NamedTemporaryFile(suffix=".pkl") as f:
            pickle.dump({"sha256": hashlib.sha256(RBF).hexdigest(), "result": r}, f)
            f.flush()
            v, problems, _n = S.decompile(RBF, decoded=f.name)
        untraced = any(p.startswith("LE X9Y9 N0 input 0") for p in problems)
        want = f"rom_13_9_q[{good[buf]}]" if buf in good else None
        if untraced != (want is None) or (want and f"1'b1, 1'b1, 1'b1, {want}" not in v):
            wrong.append(buf)
    ok &= not wrong
    print(f"{'ok:  ' if not wrong else 'FAIL:'} {name}: bit k from buffer {min(good)} + k, every other buffer a problem", wrong or "")
print("PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)
