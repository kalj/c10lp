#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#93 (goal E, one mode): `make design` is the strict flow on goal D's tables by default; GOALD=0 selects goal C's
frozen setup; DEV_UNCERTIFIED=1 is the developer flow, under which certify refuses (so its files never carry a
certificate). Checked on make's dry run and on certify itself; full builds of the examples run in the tripwire."""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
env0 = {k: v for k, v in os.environ.items() if k not in ("C10LP_GOALD", "C10LP_DEV_UNCERTIFIED",
                                                      "MAKEFLAGS", "MAKELEVEL", "MFLAGS")}   # else "Leaving directory" comes last under make test


def dry(*args):
    out = subprocess.run(["make", "-n", "design", "V=examples/pins.v", "TOP=pins", *args], cwd=HERE, env=env0,
                         capture_output=True, text=True).stdout.strip().splitlines()
    return out[-1] if out else ""


ok = True
checks = [("default: strict, goal D", dry(), lambda c: "--strict" in c and "C10LP_GOALD=${C10LP_GOALD:-1}" in c
           and "C10LP_DEV_UNCERTIFIED" not in c),
          ("GOALD=0: goal C, still strict", dry("GOALD=0"), lambda c: "--strict" in c and "C10LP_GOALD:-0" in c),
          ("DEV_UNCERTIFIED=1: no --strict, the flag set", dry("DEV_UNCERTIFIED=1"),
           lambda c: "--strict" not in c and "C10LP_DEV_UNCERTIFIED=1" in c)]
for name, cmd, good in checks:
    if not good(cmd):
        print(f"{name}: FAIL ({cmd})")
        ok = False
r = subprocess.run([sys.executable, "flow/certify.py", "--strict", "pins"], cwd=HERE,
                   env=dict(env0, C10LP_GOALD="1", C10LP_DEV_UNCERTIFIED="1"), capture_output=True, text=True)
if r.returncode == 0 or "never certified" not in (r.stdout + r.stderr):
    print(f"certify under C10LP_DEV_UNCERTIFIED=1 didn't refuse (rc {r.returncode}): FAIL")
    ok = False
print("one mode (make design defaults, the developer flag refused by certify): " + ("PASS" if ok else "FAIL"))
sys.exit(0 if ok else 1)
