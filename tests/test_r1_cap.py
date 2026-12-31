#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""npnr_io.r1_cap: router1's cap leaves room for every connection of a large design, and stays at its floor for a small one."""
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "nextpnr"))
import npnr_io as N  # noqa: E402


def net(n):
    d = {"A": "input", "B": "input", "Q": "output"}
    return {"modules": {"t": {"cells": {f"le{k}": {"port_directions": d, "connections": {"A": [k + 2], "B": ["1"], "Q": [k + 3]}} for k in range(n)}}}}


got = {n: N.r1_cap(net(n)) for n in (0, 10, 200, 201, 765, 3401)}
ok = got == {0: 600, 10: 600, 200: 600, 201: 603, 765: 2295, 3401: 10203}
print(got)
print("PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)
