#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The producer of out/measured_goald_direct.json: goal D's codes measured directly at their position (the user's
decision, 2026-12-14, docs/DECISIONS.md), by the criterion of the other direct measurements (Kepler on #45).

Input: mapping/outforce.py results whose builds read a common probe list (every hop's code cells and a control per hop:
the same cells one frame over).  For a hop u -> v, with its current model cells (switchmodel, after out/hopfix.json):
  with    = honoured builds whose forced path contains u -> v      (its own builds, and other hops' that share it)
  without = honoured builds whose forced path routes nothing into v (another source into v selects the same mux, whose
            code may share a cell with this one, as forcemeasure's corpus part counts "drives u without the hop")
A hop enters only when
  - len(with) >= 4,
  - every model cell is in the probe list, set in every build of `with` and clear in every build of `without`, and
  - its control (the cells one frame over) fails that same test (the reading can report a wrong code as wrong),
and the input file is tracked in git.  Only confirmations of the model enter: certify refuses a hop whose entry differs.

  directtable.py OUTFORCE.json [OUTFORCE.json ...]      -> out/measured_goald_direct.json (+ a per-hop report)
"""
from __future__ import annotations

import collections
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping")]
OUT = os.path.join(HERE, "out")


def tracked(path: str) -> bool:
    return subprocess.run(["git", "ls-files", "--error-unmatch", path], cwd=HERE, capture_output=True).returncode == 0


def judge(cells, idx, builds_with, builds_without):
    """True when every cell is set in every `with` build and clear in every `without` build."""
    if any(c not in idx for c in cells):
        return False
    ii = [idx[c] for c in cells]
    return (all(all(i in b for i in ii) for b in builds_with) and
            not any(any(i in b for i in ii) for b in builds_without))


def main() -> int:
    import lutpos
    import switchmodel as S
    m = S.Model()
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    table, report = {}, {}
    for f in sys.argv[1:]:
        if not tracked(f):
            raise SystemExit(f"{f} must be a tracked file")
        r = json.load(open(os.path.join(HERE, f)))
        probe = [tuple(c) for c in r.get("_probe", [])]
        if not probe:
            raise SystemExit(f"{f} has no probe list (an outforce run before the with / without reading)")
        idx = {c: i for i, c in enumerate(probe)}
        builds = []                                       # (set of hops on its forced path, set of probe indices set)
        for hop, e in r.items():
            if hop.startswith("_") or "builds" not in e:
                continue
            on = {f"{a}->{b}" for a, b in zip(e["path"], e["path"][1:])}
            for b in e["builds"]:
                if b.get("honoured") and "probe set" in b:
                    builds.append((on, set(b["probe set"])))
        for hop in (h for h in r if not h.startswith("_")):
            u, v = hop.split("->")
            mc = m.bits(u, v)
            if not mc:
                report[hop] = "no model cells (unpriced)"
                continue
            cells = [(fr, i + lutpos.PLANE_START[p]) for fr, i, p in mc]
            w = [s for on, s in builds if hop in on]
            wo = [s for on, s in builds if not any(h_.endswith("->" + v) for h_ in on)]
            ctrl = [(fr + 1, row) for fr, row in cells]
            if len(w) < 4:
                report[hop] = f"{len(w)} builds with the hop (< 4)"
            elif not judge(cells, idx, w, wo):
                report[hop] = "code cells not set in every build with the hop and clear in every build without it"
            elif judge(ctrl, idx, w, wo):
                report[hop] = "the control passed too (the reading can't tell a wrong code here)"
            else:
                table[hop] = {"cells": sorted(list(c) for c in mc), "builds": len(w), "without": len(wo), "evidence": f}
                report[hop] = f"measured: {len(w)} builds with, {len(wo)} without; control rejected"
    json.dump(table, open(os.path.join(OUT, "measured_goald_direct.json"), "w"), indent=0, sort_keys=True)
    json.dump(report, open(os.path.join(OUT, "measured_goald_direct_report.json"), "w"), indent=0, sort_keys=True)
    print(f"{len(table)} hops measured directly -> out/measured_goald_direct.json; not entered: "
          f"{dict(collections.Counter(v for v in report.values() if not v.startswith('measured')))}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
