#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Regression suite: every board-tested example through `make design`'s full check, after a table change.

Each example (EXAMPLES) goes Yosys -> nextpnr -> asm.py, then the Quartus cross-check (exact except the RCF-mode
bit, every branch honoured), timing, the gate and the periphery check (flow/design.py), plus certify.py's verdict.
A design that was exact and no longer is means a table change broke it (2026-12-01: later corrections moved the
multiply design's route, 2 cells off).  Results with the tables' fingerprint -> out/regress.json.  Needs Quartus.

  regress.py [NAME ...]        (default: all)
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # the repo root
EXAMPLES = [("examples/pins.v", "pins"), ("examples/cnt_en.v", "cnt_en"), ("examples/cnt_clr.v", "cnt_clr"),
            ("examples/cnt_sclr.v", "cnt_sclr"), ("examples/lock.v", "lock"), ("examples/rom.v", "rom"),
            ("examples/mul.v", "mul"), ("examples/combout_issue47.v", "combout")]   # #47: a registered LE's LUT output to Q


def main() -> int:
    want = set(sys.argv[1:])
    res = {}
    record = []                                          # designs to add to certify's ledger, after the run (#16)
    for src, top in EXAMPLES:
        if want and top not in want:
            continue
        t0 = time.time()
        r = subprocess.run([sys.executable, "flow/design.py", src, top], cwd=HERE, capture_output=True, text=True)
        out = r.stdout + r.stderr
        if r.returncode == 0:                        # exact against Quartus: its hops into certify.py's ledger, but only
            record.append(top)                       # after the run (issue #16: mid-run, later designs saw other tables)
        c = subprocess.run([sys.executable, "flow/certify.py", top], cwd=HERE, capture_output=True, text=True)
        d = re.search(r"core bits differing (\d+)", out)
        tb = re.search(r"tables: (\w+)", out)
        res[top] = {"pass": r.returncode == 0, "differing": int(d[1]) - 1 if d else None,
                    "certified": c.returncode == 0, "tables": tb[1] if tb else None, "seconds": round(time.time() - t0)}
        print(f"{top:10s} {'PASS' if r.returncode == 0 else 'FAIL'}  cells off {res[top]['differing']}  "
              f"{'certified' if c.returncode == 0 else 'not certified'}", flush=True)
    bad = [t for t, e in res.items() if not e["pass"]]
    # Kepler on #74 (2026-12-26): the ledger (verified_hops.json, design_keys.json) is written only when every design
    # passed, so a failed run can't leave a half-updated ledger behind
    if bad:
        print(f"ledger not written: {len(bad)} design(s) failed ({', '.join(bad)})")
    else:
        for top in record:
            subprocess.run([sys.executable, "flow/certify.py", "--record", top], cwd=HERE, capture_output=True)
    p = os.path.join(HERE, "out", "regress.json")
    json.dump(res, open(p, "w"), indent=1)
    print(f"{len(res) - len(bad)}/{len(res)} pass" + (f"; FAILED: {bad}" if bad else ""))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
