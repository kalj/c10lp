#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#117: the released merged table follows from the recorded inputs, byte for byte (mapping/mergesolved.py --release --check).  Control: with one
reject list left out the same check says DIFFERENT."""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "mapping"))
import mergesolved  # noqa: E402


def merge(args) -> tuple:
    p = subprocess.run([sys.executable, os.path.join(HERE, "mapping", "mergesolved.py"), *args, "--check"], capture_output=True, text=True)
    return p.returncode, p.stdout


rc, out = merge(["--release"])
good = rc == 0 and "measured_classsolve_accepted.json: the same, byte for byte" in out
print("ok:   the released table follows from its inputs" if good else f"FAIL: {out[:400]}")
rc, out = merge(mergesolved.RELEASE[:-2])
control = rc == 1 and "measured_classsolve_accepted.json: DIFFERENT" in out
print(f"{'ok:  ' if control else 'FAIL:'} control: without {mergesolved.RELEASE[-1]} it doesn't")
print("PASS" if good and control else "FAIL")
sys.exit(0 if good and control else 1)
