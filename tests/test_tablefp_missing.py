#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Kepler on #95 (2026-12-28): benny's worktrees lacked three tables (routemap_clean / selmap / tapforce.json, then
untracked) and tablefp hashed them as '-', silently: r3-277's records named fingerprint d43b974b where zen had 6cf9ac85
at the same commit.  Now:
  1. every table the fingerprint lists is present here, and the tracked ones are tracked (the three are now);
  2. a listed table that is missing stops fingerprint() (control: hide one), unless C10LP_ALLOW_MISSING_TABLES=1."""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "lib"))
os.environ.setdefault("C10LP_GOALD", "1")
import tablefp as T  # noqa: E402

ok = True
tracked = set(subprocess.run(["git", "ls-files", "out"], cwd=HERE, capture_output=True, text=True).stdout.split())
for f in ("routemap_clean.json", "selmap.json", "tapforce.json"):
    if "out/" + f not in tracked:
        print("FAIL: not tracked:", f); ok = False

fp = T.fingerprint()                                    # 1: all present, no stop

real = os.path.exists
os.path.exists = lambda p: False if p.endswith(os.sep + "selmap.json") else real(p)
try:
    T.fingerprint()
    print("FAIL: a missing table did not stop the fingerprint"); ok = False
except SystemExit as e:
    if "selmap.json" not in str(e):
        print("FAIL: wrong stop:", e); ok = False
os.environ["C10LP_ALLOW_MISSING_TABLES"] = "1"
try:
    if T.fingerprint() == fp:
        print("FAIL: allowed fingerprint without a table equals the full one"); ok = False
except SystemExit as e:
    print("FAIL: stopped although allowed:", e); ok = False
os.path.exists = real

print("PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)
