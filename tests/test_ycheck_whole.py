#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Regression test for issue #9: the Quartus comparison covers the whole file.

From the baseline (standing in for Quartus's build) a file is made with the RCF-mode bit set and its consequences
applied (frame CRC recomputed, header sum bit and header CRC): ycheck.whole_file must accept it.  Then one change at a
time must be caught: a core bit, a header byte, a frame-0 byte, a CRC byte of another frame, an extra byte.

  python3 tests/test_ycheck_whole.py        (exit 0 on pass)
"""
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping")]
import lutpatch  # noqa: E402
import rbfgeom  # noqa: E402
import ycheck  # noqa: E402


def main() -> int:
    q = open(os.path.join(HERE, "out", "lo_quartus_0000.rbf"), "rb").read()
    g = rbfgeom.infer(q)
    ours = bytearray(q)
    f, by, b = ycheck.RCF_MODE_BIT
    ours[g.preamble + f * g.frame + by] |= 1 << b
    lutpatch.patch_crc(ours, g)
    # the RCF-mode bit's header-sum weight, +32 (#70: ours - Quartus's in 31 / 31 cross-check pairs); CRC recomputed
    lutpatch.set_header_sum(ours, (lutpatch.header_sum(q) + ycheck.RCF_MODE_WEIGHT) % (1 << 32))
    cases = [("the RCF-mode bit and its checksums", bytes(ours), True)]
    for name, off in (("a core bit", g.preamble + 300 * g.frame + 10), ("a header byte", 5),
                      ("a frame-0 byte", g.preamble + 100), ("another frame's CRC byte", g.preamble + 300 * g.frame + 253)):
        t = bytearray(ours)
        t[off] ^= 4
        cases.append((name, bytes(t), False))
    cases.append(("an extra byte", bytes(ours) + b"\xff", False))
    # #70 (Kepler): a wrong header sum with a recomputed header CRC must be caught (it was forgiven before)
    for v in (0xFFF1FB36, 0, 0x12345678):
        t = bytearray(ours)
        lutpatch.set_header_sum(t, v, cross_check=False)
        cases.append((f"header sum 0x{v:08X} (CRC recomputed)", bytes(t), False))
    ok = True
    for name, data, want in cases:
        got = not ycheck.whole_file(data, q)
        good = got == want
        ok &= good
        print(f"{name}: {'accepted' if got else 'caught'} -> {'PASS' if good else 'FAIL'}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
