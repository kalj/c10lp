#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The examples tripwire (Karl, 2026-12-16): build the five board-tested examples in strict mode and compare each
bitstream's hash with the expected one for the active mode (out/examples_expected.json).  A change to shared code or
tables that moves any of them shows here.  Goal C's mode is frozen since 2026-12-16 (the tag goal-c is its reference),
so the expected hashes are kept for goal D (C10LP_GOALD=1); the goal-C entries are the release's, for reference.

  examples_check.py [--record]      (--record: write the current hashes as the active mode's expected ones)
  Needs the strict database and the decoder cache built for the active mode (make strict-db; flow/sdecode.py build).
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXAMPLES = ("pins", "lock", "cnt_en", "cnt_clr", "cnt_sclr")
EXPECTED = os.path.join(HERE, "out", "examples_expected.json")


def main() -> int:
    mode = "goald" if os.environ.get("C10LP_GOALD") == "1" else "goalc"
    env = dict(os.environ, C10LP_REGIONS="4,8,9,14", C10LP_STRICTPLACE="1", NPNR_PAR="2")
    got, ok = {}, True
    for t in EXAMPLES:
        r = subprocess.run(["make", "design", f"V=examples/{t}.v", f"TOP={t}", "STRICT=1", "NOCHECK=1"], cwd=HERE,
                           capture_output=True, text=True, env=env)
        out = r.stdout + r.stderr
        rbf = os.path.join(HERE, "out", f"ypnr_{t}.rbf")
        cert = "certified by construction" in out and "STRICT: REFUSED" not in out
        got[t] = hashlib.sha256(open(rbf, "rb").read()).hexdigest()[:16] if os.path.exists(rbf) and cert else None
        ok &= got[t] is not None
    exp = json.load(open(EXPECTED)) if os.path.exists(EXPECTED) else {}
    if "--record" in sys.argv:
        exp[mode] = got
        json.dump(exp, open(EXPECTED, "w"), indent=1, sort_keys=True)
        print(f"recorded the {mode} hashes: {got} -> out/examples_expected.json")
        return 0 if ok else 1
    want = exp.get(mode, {})
    for t in EXAMPLES:
        same = want.get(t) == got[t]
        ok &= same
        print(f"{t:9} {got[t]}  {'same' if same else 'DIFFERS from ' + str(want.get(t))}")
    print(f"examples ({mode}): {'PASS' if ok else 'FAIL'}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
