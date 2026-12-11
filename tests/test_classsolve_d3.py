#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Regression test for external review finding D3 (mapping/classsolve.py): companions' cells must not end up in a code.

A synthetic index: one switch u -> v at 8 positions of a class, 40 positive builds; each positive also routes two
companion switches that always come with it; 50 more builds route each companion without v; 100 builds route nothing
near.  Each switch sets one cell of its own.  The solver must return exactly the switch's own cell (before the
per-companion background, the companions' cells stayed: 50 of 300 negatives fell under the 20% threshold).

  python3 tests/test_classsolve_d3.py        (exit 0 on pass)
"""
import collections
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping")]
import classsolve as CS  # noqa: E402

ROW = CS.ROW


def main() -> int:
    xs = list(range(5, 13))                                # 8 positions, one row
    anc = {(x, 5): (100 * x, 1000) for x in range(0, 20)}
    own, comp_a, comp_b = (2, -10), (5, -20), (7, -30)     # each switch's one cell, relative to v's anchor
    cell = lambda x, rel: (anc[(x, 5)][0] + rel[0]) * ROW + anc[(x, 5)][1] + rel[1]
    names, cells, hops = [], [], []

    def build(x, with_v, with_a, with_b):
        hs, cs = [], []
        v = f"LOCAL_INTERCONNECT_X{x}_Y5_N0_I3"
        if with_v:
            hs.append((f"R4_X{x - 1}_Y5_N0_I1", v)); cs.append(cell(x, own))
        if with_a:
            hs.append((f"LE_BUFFER_X{x}_Y5_N0_I0", f"R4_X{x - 1}_Y5_N0_I1")); cs.append(cell(x, comp_a))
        if with_b:
            hs.append((f"R4_X{x + 1}_Y5_N0_I7", f"LOCAL_INTERCONNECT_X{x}_Y5_N0_I9")); cs.append(cell(x, comp_b))
        names.append(f"synthetic_{len(names)}"); hops.append(hs); cells.append(np.array(sorted(cs), dtype=np.int64))

    for i in range(40):
        build(xs[i % 8], True, True, True)
    for i in range(50):
        build(xs[i % 8], False, True, False)
    for i in range(50):
        build(xs[i % 8], False, False, True)
    for i in range(100):
        build(xs[i % 8], False, False, False)
    every, into, keyed = collections.defaultdict(list), collections.defaultdict(set), collections.defaultdict(list)
    k = ("R4", 1, -1, 0, "LOCAL_INTERCONNECT", 3, "synthetic")
    for b, hs in enumerate(hops):
        for u, v in hs:
            every[(u, v)].append(b)
            into[v].add(b)
            if v.endswith("_I3") and v.startswith("LOCAL_INTERCONNECT"):
                keyed[k].append((b, v))
    CS._IX = dict(ix={"names": names, "cells": cells, "hops": hops}, anc=anc, every=every, into=into, keyed=keyed,
                  m=None, held=set())
    CS.model_window = lambda _k, _v: ((-20, 20), (-60, 10))  # the model's mux location: the switch's own area
    _k, rec, why = CS.solve_key(k)
    code = rec and rec["code"]
    ok = why == "accepted" and code == [list(own)]
    print(f"D3 regression: {why}, code {code} (want {[list(own)]}) -> {'PASS' if ok else 'FAIL'}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
