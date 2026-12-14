#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Issue #38: certify.py --strict warns when an async clear drives >= 2 registers over ordinary routing, and not for
one register, a clock enable or a design without clears.
  python3 tests/test_clear_warning.py        (exit 0 on pass)
"""
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping")]
import certify  # noqa: E402


def netlist(dffs):
    cells = {f"r{i}": {"type": "DFF", "connections": dict(D=[100 + i], CLK=[2], Q=[200 + i], **c)} for i, c in enumerate(dffs)}
    return {"modules": {"top": {"cells": cells, "netnames": {"rst_n": {"bits": [7]}, "en": {"bits": [8]}}}}}


def warns(dffs):
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump(netlist(dffs), f)
    try:
        return certify.clear_warnings("t", f.name)
    finally:
        os.unlink(f.name)


def main() -> int:
    three = warns([{"CLRN": [7]}] * 3)
    one = warns([{"CLRN": [7]}, {}])
    enables = warns([{"EN": [8]}] * 4)
    const = warns([{"CLRN": ["1"]}] * 3)                 # a CLRN tied to a constant: no net, no warning (#38 nit)
    missing = certify.clear_warnings("t", "/nonexistent/npnr_t.json")
    ok = (len(three) == 1 and "rst_n drives 3 registers" in three[0] and not one and not enables and not const
          and len(missing) == 1 and "skipped" in missing[0])
    print(f"3 on one clear: {len(three)} warning; 1 on a clear: {len(one)}; 4 enables: {len(enables)}; 3 on a constant: "
          f"{len(const)}; netlist missing: {missing} -> {'PASS' if ok else 'FAIL'}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
