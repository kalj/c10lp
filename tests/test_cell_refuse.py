#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Kepler on #80 (2026-12-26): the independent checkers (sdecode, snetlist) refuse a cell address they can't normalise
instead of falling back to the raw one. Control: with normalisation forced to fail, both must refuse; with it working,
a plane-boundary cell must come back normalised (raw (339, 253, 5) is (339, 2, 4), rd188169's case)."""
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping", "nextpnr")]
import routegraph as G  # noqa: E402
import sdecode  # noqa: E402
import snetlist  # noqa: E402

ok = True
for mod in (sdecode, snetlist):
    if mod._cell(339, 253, 5) != (339, 2, 4):
        print(f"{mod.__name__}: boundary cell not normalised: FAIL"); ok = False
    real = G.cell_of
    G.cell_of = lambda *a: None
    try:
        mod._cell(339, 253, 5)
        print(f"{mod.__name__}: un-normalisable cell accepted: FAIL"); ok = False
    except SystemExit:
        pass
    finally:
        G.cell_of = real
print("checkers refuse un-normalisable cells: " + ("PASS" if ok else "FAIL"))
sys.exit(0 if ok else 1)
