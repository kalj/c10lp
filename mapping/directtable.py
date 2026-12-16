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


EXPLAINED = {}


def main() -> int:
    import lutpos
    import switchmodel as S
    m = S.Model()
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    table, report = {}, {}
    global EXPLAINED
    xf = os.path.join("out", "directtable_explained.json")
    if os.path.exists(os.path.join(HERE, xf)):
        if not tracked(xf):
            raise SystemExit(f"{xf} must be a tracked file")
        EXPLAINED = json.load(open(os.path.join(HERE, xf)))
    explained_here = {}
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
            cnt = lambda c: [sum(1 for b in w if c in idx and idx[c] in b), sum(1 for b in wo if c in idx and idx[c] in b)]
            # completeness (Kepler on #45): window cells outside the code set in every build with the hop and clear in
            # >= 95% of builds without it; needs a run with --probe-window (else only code cells and controls are read)
            win = r.get("_probe_window")
            extra = None
            if win and w:
                pf, pr = win
                near = {(fr + df, row + dr) for fr, row in cells for df in range(-pf, pf + 1) for dr in range(-pr, pr + 1)}
                extra = sorted([c[0], c[1], *cnt(c)] for c in near - set(cells)
                               if c in idx and all(idx[c] in b for b in w)
                               and sum(1 for b in wo if idx[c] in b) <= 0.05 * max(len(wo), 1))
                # cells shown to be another hop's (#45: out/directtable_explained.json, a tracked file with the evidence
                # per cell: mapping/outattr.py counts over the corpus index) leave the list
                xp = EXPLAINED.get(hop, {})
                if xp:
                    rec_x = [c for c in extra if f"{c[0]},{c[1]}" in xp]
                    extra = [c for c in extra if f"{c[0]},{c[1]}" not in xp]
                    explained_here[hop] = [[c[0], c[1], xp[f"{c[0]},{c[1]}"]] for c in rec_x]
            # the completeness reading must be able to fail: a code cell dropped on purpose must show as such a cell
            cdrop = None
            if win and w and len(cells) >= 2:
                c0 = cells[0]
                cdrop = (c0 in idx and all(idx[c0] in b for b in w)
                         and sum(1 for b in wo if idx[c0] in b) <= 0.05 * max(len(wo), 1))
            rec = {"completeness control (a dropped code cell is found)": cdrop,
                   "with": len(w), "without": len(wo), "code cells [frame, row, set with, set without]":
                   [[c[0], c[1], *cnt(c)] for c in cells], "control": [[c[0], c[1], *cnt(c)] for c in ctrl],
                   "cells outside the code set with, clear without": extra,
                   "cells explained as another hop's (directtable_explained.json)": explained_here.get(hop, [])}
            if len(w) < 4:
                rec["verdict"] = f"{len(w)} builds with the hop (< 4)"
            elif not judge(cells, idx, w, wo):
                rec["verdict"] = "code cells not set in every build with the hop and clear in every build without it"
            elif judge(ctrl, idx, w, wo):
                rec["verdict"] = "the control passed too (the reading can't tell a wrong code here)"
            elif cdrop is False:
                rec["verdict"] = "the completeness control failed (a dropped code cell isn't found)"
            elif extra:
                rec["verdict"] = "held: cells outside the code set with the hop and clear without it (incomplete code?)"
            elif extra is None:
                rec["verdict"] = "no completeness reading (run outforce with --probe-window)"
            else:
                table[hop] = {"cells": sorted(list(c) for c in mc), "builds": len(w), "without": len(wo), "evidence": f}
                rec["verdict"] = f"measured: {len(w)} builds with, {len(wo)} without; control rejected; no cell outside the code"
            report[hop] = rec
    json.dump(table, open(os.path.join(OUT, "measured_goald_direct.json"), "w"), indent=0, sort_keys=True)
    json.dump(report, open(os.path.join(OUT, "measured_goald_direct_report.json"), "w"), indent=0, sort_keys=True)
    print(f"{len(table)} hops measured directly -> out/measured_goald_direct.json; not entered: "
          f"{dict(collections.Counter((v if isinstance(v, str) else v['verdict']) for v in report.values() if not (v if isinstance(v, str) else v['verdict']).startswith('measured')))}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
