#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Kepler on #108: a design on exchanged pins must not pass.  The assembler and the decompiler each have a pin table; here the
decompiler's has two of the four inputs exchanged, as if the assembler had put them on each other's pins.  The `lock` example
(a code of four different inputs) as built: proven; each of the six exchanges: not proven."""
import itertools
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping", "nextpnr")]
os.chdir(HERE)
import snetlist  # noqa: E402

need = [os.path.join(HERE, "out", f) for f in ("ypnr_lock.rbf", "lock.json", "decoded_lock.pkl", "npnr_lock_routed.json")]
if not all(map(os.path.exists, need)):
    print("SKIP: the lock example isn't built (make examples, goal D, STRICT=1)")
    sys.exit(0)
if os.path.getmtime(need[2]) < os.path.getmtime(need[0]):
    # make regress builds the same examples outside strict mode, without decoding them (31 Dec: a failure that looked like the design's)
    print("the lock example was rebuilt without its decoder (make regress?): build it again, C10LP_GOALD=1 python3 flow/examples_check.py\nFAIL")
    sys.exit(1)
rbf, right, good = open(need[0], "rb").read(), dict(snetlist.PINS), True
with tempfile.TemporaryDirectory() as td:
    for pair in [None, *itertools.combinations(sorted(right), 2)]:
        snetlist.PINS = dict(right)
        if pair:
            snetlist.PINS[pair[0]], snetlist.PINS[pair[1]] = right[pair[1]], right[pair[0]]
        src, problems, n = snetlist.decompile(rbf, ("K", "A", "B", "C", "D", "Q"), snetlist.reg_names_yosys("lock"), need[2])
        p = os.path.join(td, "decoded.v")
        open(p, "w").write(src)
        ok = snetlist.prove("lock", p)[0] and not problems
        good &= ok == (pair is None)
        print(f"{'as built' if not pair else right[pair[0]] + ' and ' + right[pair[1]] + ' exchanged'}: {'proven' if ok else 'not proven'}"
              f" -> {'ok' if ok == (pair is None) else 'WRONG'}")
print("PASS" if good else "FAIL")
sys.exit(0 if good else 1)
