#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Rewrite the .gitignore whitelist of out/ from the tracked out/ files (issue #20; tests/test_gitignore.py checks it).
  python3 flow/whitelist.py        (or: make whitelist)
"""
import os
import subprocess

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
tracked = sorted(subprocess.run(["git", "ls-files", "--", "out/"], cwd=HERE, capture_output=True, text=True).stdout.split())
p = os.path.join(HERE, ".gitignore")
lines = open(p).read().splitlines()
keep = [ln for ln in lines if not ln.startswith("!out/")]
i = keep.index("out/*") + 2                              # after "out/*" and its comment line
open(p, "w").write("\n".join(keep[:i] + [f"!{f}" for f in tracked] + keep[i:]) + "\n")
print(f"{len(tracked)} tracked out/ files whitelisted")
