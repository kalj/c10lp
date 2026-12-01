#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""M7: the empty design with one global setting changed (xdev ZQ_VARIANTS: unused-pin reservation, dual-purpose
configuration pins, default I/O standard), against the baseline: which core cells (and how many periphery bytes)
each setting controls, and how many of them are among the cells basegen.py doesn't yet explain.

  zqprobe.py [NPAR]
"""
from __future__ import annotations

import concurrent.futures as cf
import io
import contextlib
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # the repo root
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping")]
import basegen as B  # noqa: E402
import explain as E  # noqa: E402
import rbfgeom  # noqa: E402
import xdev  # noqa: E402

OUT = os.path.join(HERE, "out")


def main() -> int:
    npar = int(sys.argv[1]) if len(sys.argv) > 1 else 5
    jobs = [xdev.Job("c10_016", f"zq:{v}", (10, 10, 0), "vidorlo") for v in xdev.ZQ_VARIANTS]
    with cf.ThreadPoolExecutor(npar) as ex:
        res = dict(zip([j.name for j in jobs], ex.map(lambda j: xdev.build_one(j, OUT, False).get("ok"), jobs)))
    base = open(os.path.join(OUT, "lo_quartus_0000.rbf"), "rb").read()
    zb = xdev.load(OUT, jobs[0].name)
    print("zq:base equals the baseline:", zb == base)
    # the cells basegen doesn't explain (its rules' complement within the truth)
    g = rbfgeom.infer(base)
    truth = B.core_cells(base, g)
    with contextlib.redirect_stdout(io.StringIO()):
        B.main()
    gen = B.LAST_GEN
    for j in jobs[1:]:
        b = xdev.load(OUT, j.name)
        if b is None:
            print(f"{j.design}: build failed")
            continue
        d = sorted(E.core_diff(base, b))
        per = sum(1 for i in range(32 + 255, 32 + 37 * 255) if base[i] != b[i])
        unexpl = len(set(d) & (truth - gen)) if gen is not None else "?"
        print(f"{j.design:22s} core cells differing {len(d):4d} (in the unexplained set: {unexpl}), periphery bytes {per}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
