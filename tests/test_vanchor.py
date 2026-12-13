#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Goal D: keys for wires starting where there is no LAB (classsolve.vanchor / key_of).  A LAB keeps its own anchor
and class; an M9K / DSP column, column 0 and the hole get grid anchors and an N class; the I/O rows get none.
  python3 tests/test_vanchor.py        (exit 0 on pass)
"""
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping")]
import basegen as B  # noqa: E402
import classsolve as CS  # noqa: E402
import muxanalyse as MA  # noqa: E402


def main() -> int:
    anc = {(x, y): (f0, l0) for (x, y), f0, l0 in B.labs()}
    ok = True
    ok &= CS.vanchor(4, 10, anc) == anc[(4, 10)]                          # a LAB: its own
    ok &= CS.vanchor(13, 10, anc) == (anc[(12, 10)][0] + 35, anc[(12, 10)][1])   # M9K column
    ok &= CS.vanchor(5, 16, anc) == (anc[(5, 10)][0], anc[(10, 16)][1])    # the hole
    ok &= CS.vanchor(5, 0, anc) is None                                     # an I/O row
    k_lab = CS.key_of("R4_X8_Y10_N0_I3", "C4_X6_Y10_N0_I5", anc, MA)
    k_m9k = CS.key_of("R4_X16_Y10_N0_I3", "C4_X13_Y10_N0_I5", anc, MA)
    ok &= k_lab[-1] == MA.pclass(6, 10) and k_m9k[-1].startswith("N13")
    # certify.rel at a position without a LAB (holdout crashed with KeyError (13, 8), worker r3-108)
    import certify
    import switchmodel as S
    st = certify.Strict(S.Model())
    r = st.rel([(anc[(12, 8)][0] + 40, 5, 4)], (13, 8))
    ok &= isinstance(r, list) and len(r) == 1
    print(f"anchors and classes: {k_lab[-1]}, {k_m9k[-1]}; rel at X13Y8: {r} -> {'PASS' if ok else 'FAIL'}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
