#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The producer of out/measured_iopath_hold.json (issue #8): hold or release a released pin-path code, keeping the
table and the hold file consistent and every hold explained.

  iopath_hold.py hold U->V --reason TEXT [--evidence FILE]
        move the code of U->V from out/measured_iopath.json to the hold file (the code is kept there, so a release
        can restore it); certify then says "not measured" for the hop
  iopath_hold.py release U->V --evidence FILE [--code F,R F,R ...]
        put the code back (or the given corrected code) with a "source" naming the evidence; the evidence file must
        exist and be tracked
  iopath_hold.py list
        every held hop with its reason

A hold entry is {"reason": ..., "evidence": ..., "code": [[frame, row], ...], "held": DATE}; older entries are plain
reason strings (held before this tool; their codes are in the git history of measured_iopath.json).
"""
from __future__ import annotations

import datetime
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(HERE, "out")
TABLE = os.path.join(OUT, "measured_iopath.json")
HOLD = os.path.join(OUT, "measured_iopath_hold.json")


def tracked(path: str) -> bool:
    r = subprocess.run(["git", "ls-files", "--error-unmatch", path], cwd=HERE, capture_output=True)
    return r.returncode == 0


def main() -> int:
    a = sys.argv[1:]
    if not a or a[0] not in ("hold", "release", "list"):
        raise SystemExit(__doc__)
    t, h = json.load(open(TABLE)), json.load(open(HOLD))
    if a[0] == "list":
        for k, e in sorted(h.items()):
            why = e if isinstance(e, str) else e.get("reason") or e.get("why") or json.dumps(e)[:120]
            print(f"{k}: {why}")
        return 0
    hop = a[1]
    opt = lambda k: a[a.index(k) + 1] if k in a else None
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    if a[0] == "hold":
        if hop not in t:
            raise SystemExit(f"{hop} is not in the table")
        reason = opt("--reason")
        if not reason:
            raise SystemExit("a hold needs --reason")
        h[hop] = {"reason": reason, "evidence": opt("--evidence"), "code": t.pop(hop)["cells"], "held": now}
    else:
        ev = opt("--evidence")
        if not ev or not os.path.exists(os.path.join(HERE, ev)) or not tracked(ev):
            raise SystemExit("a release needs --evidence naming a tracked file")
        if hop not in h:
            raise SystemExit(f"{hop} is not held")
        e = h.pop(hop)
        if "--code" in a:
            i = a.index("--code") + 1
            code = []
            while i < len(a) and not a[i].startswith("--"):
                f, r = a[i].split(",")
                code.append([int(f), int(r)])
                i += 1
        elif isinstance(e, dict) and (e.get("code") or e.get("cells")):
            code = e.get("code") or e.get("cells")
        else:
            raise SystemExit(f"{hop} was held without its code: give --code")
        t[hop] = {"cells": code, "source": f"released {now}: {ev}"}
    json.dump(t, open(TABLE, "w"), separators=(",", ":"))
    json.dump(h, open(HOLD, "w"), separators=(",", ":"))
    print(f"{a[0]} {hop}: table {len(t)} codes, {len(h)} held (rebuild: make chipdb strict-db; python3 flow/sdecode.py build)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
