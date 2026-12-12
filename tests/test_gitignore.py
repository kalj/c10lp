#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Issue #20: the .gitignore whitelist of out/ must name exactly the tracked out/ files (a new table is easy to leave
out of a commit otherwise).

  python3 tests/test_gitignore.py        (exit 0 on pass)
"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main() -> int:
    tracked = set(subprocess.run(["git", "ls-files", "--", "out/"], cwd=HERE, capture_output=True, text=True).stdout.split())
    listed = {ln[1:] for ln in open(os.path.join(HERE, ".gitignore")).read().splitlines() if ln.startswith("!out/")}
    ok = tracked == listed
    print(f".gitignore whitelist {len(listed)}, tracked out/ files {len(tracked)}: "
          f"{'PASS' if ok else 'FAIL'}; tracked, not listed: {sorted(tracked - listed)[:5]}; listed, not tracked: "
          f"{sorted(listed - tracked)[:5]}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
