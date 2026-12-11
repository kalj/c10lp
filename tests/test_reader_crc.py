#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Regression test: the corpus readers must not count a frame's CRC bytes as configuration cells (external review, PR #1).

Each frame is 255 bytes; bytes 253-254 are its CRC-16.  Planes start 251-252 rows apart, so a CRC byte has the row number
of a real cell of the next plane: counted as a cell, checksum bits posed as mux cells (2026-12-11: 120 of the worker's
134 failing keys).  A synthetic bitstream (the empty design with bits added only in bytes 253 / 254 of some frames) must
give no cells in classsolve._one and fzreduce.cells; one bit in byte 100 must give exactly one cell.

  python3 tests/test_reader_crc.py        (exit 0 on pass)
"""
import json
import os
import sys
import tempfile

import numpy as np

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping")]
import classsolve as CS  # noqa: E402
import fzreduce as R  # noqa: E402


def main() -> int:
    zero = bytearray(open(os.path.join(HERE, "out", "lo_quartus_0000.rbf"), "rb").read())
    crc = bytearray(zero)
    for f in (100, 400, 900):                            # set every bit of bytes 253 and 254 of three frames
        for b in (253, 254):
            crc[32 + f * 255 + b] = 0xFF
    one = bytearray(zero)
    one[32 + 500 * 255 + 100] |= 0x10 if not zero[32 + 500 * 255 + 100] & 0x10 else 0x20
    CS._init()
    R.ZERO = np.frombuffer(bytes(zero), dtype=np.uint8)
    ok = True
    with tempfile.TemporaryDirectory() as d:
        for name, data, want in (("crc", crc, 0), ("one", one, 1)):
            rbf = os.path.join(d, f"t_{name}.rbf")
            open(rbf, "wb").write(bytes(data))
            json.dump({"paths": {}}, open(rbf[:-4] + ".route.json", "w"))
            got_index = len(CS._one(rbf[:-4] + ".route.json")[1])
            got_fz = len(R.cells(bytes(data), R.ZERO))
            good = got_index == want and got_fz == want
            ok &= good
            print(f"{name}: classsolve._one {got_index} cells, fzreduce.cells {got_fz} (want {want}) -> {'PASS' if good else 'FAIL'}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
