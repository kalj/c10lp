#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#96: a RAM of more than 9 bits with starting contents is refused, as no Quartus build from Verilog has shown the order of its 36 bits in the contents;
without contents, or with contents in a RAM of 9 bits, it isn't refused for that."""
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("flow", "lib")]
import design  # noqa: E402

ok, n = True, iter(range(2, 9999))


def block(wide: bool, init: str) -> tuple:
    w, a = (36, 8) if wide else (9, 9)
    con = {p: [next(n) for _ in range(k)] for p, k in (("PORT_R_ADDR", a), ("PORT_W_ADDR", a), ("PORT_W_WR_DATA", w), ("PORT_R_RD_DATA", w), ("PORT_W_WR_EN", 1))}
    c = {"type": "C10LP_M9K_RAMW" if wide else "C10LP_M9K_RAM", "connections": con, "parameters": {"INIT": init}}
    return c, {"cells": {"m": c}, "ports": {"Q": {"bits": con["PORT_R_RD_DATA"]}}}


for what, wide, init, refused in (("36 bits, contents", True, "x" * 9000 + "1" + "0" * 215, True), ("36 bits, contents 0", True, "0" * 9216, False),
                                  ("36 bits, contents left open", True, "x" * 9216, False), ("9 bits, contents", False, "1" * 4608, False)):
    why = design.unsupported_ram_block(*block(wide, init))
    good = bool(why) == refused
    ok &= good
    print(f"  {what}: {why}: {'ok' if good else 'WRONG'}")
print("PASS" if ok else "FAIL")
sys.exit(not ok)
