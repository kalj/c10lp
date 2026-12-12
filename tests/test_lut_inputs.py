#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Issue #12: a LUT with one net on two inputs is refused (it would get one physical input for both).
  python3 tests/test_lut_inputs.py        (exit 0 on pass)
"""
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping")]
import asm  # noqa: E402


def main() -> int:
    ok = True
    try:
        asm.check_lut_inputs("lut0", {"inputs": {"DATAA": "n1", "DATAB": "n2", "DATAC": "1'b0"}})
        good = True
    except SystemExit:
        good = False
    try:
        asm.check_lut_inputs("lut1", {"inputs": {"DATAA": "n1", "DATAB": "n1"}})
        refused = False
    except SystemExit as e:
        refused = "same net" in str(e)
    ok = good and refused
    print(f"distinct nets accepted: {good}; one net on two inputs refused: {refused} -> {'PASS' if ok else 'FAIL'}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
