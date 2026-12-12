#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The measurement behind the corrected code of C16_X3_Y1_N0_I7 -> C16_X3_Y12_N0_I0 (2026-12-11, 315dfd0), re-runnable.

Part 1 (Quartus fits): one-net fz designs whose D~input route starts at C16_X3_Y1/7.  D~input is forced along
C16_X3_Y1/7 -> C16_X3_Y12/0 -> X -> a local line feeding DATAD at the source LE, for one LAB per distinct continuation X
(found with the switch model: X a first hop out of C16_X3_Y12/0 that reaches a line of that LAB).  Per build: whether
the route was honoured, the route Quartus used for D~input, and the cells (171, 760) (the released code) and
(168, 755) (the added cell) at their real bytes.
Part 2 (no fit): over the Quartus corpus, the builds that drive C16_X3_Y1/7 with and without the hop to C16_X3_Y12/0,
and how often each cell is set: a cell of the previous hop (into C16_X3_Y1/7) would be set without the hop too.

  c16measure.py [--no-fit]                    -> out/c16measure.json
"""
from __future__ import annotations

import collections
import glob
import json
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping")]
OUT = os.path.join(HERE, "out")
CORPUS = os.environ.get("C10LP_CORPUS", os.path.expanduser("~/.cache/c10lp-corpus"))
SRC, MID = "C16_X3_Y1_N0_I7", "C16_X3_Y12_N0_I0"
CELLS = {"released (171, 760)": (171, 760), "added (168, 755)": (168, 755)}


def continuations():
    """One (LAB, path) per distinct first hop out of MID that reaches a DATAD-feeding line (even slot) of that LAB."""
    import basegen as B
    import switchmodel as S
    m = S.Model()
    anc = {(x, y) for (x, y), _f, _l in B.labs()}
    dw = json.load(open(os.path.join(OUT, "limux_dw.json")))
    li = {k for k in (dw.get("codes", dw) if isinstance(dw, dict) else dw) if k.startswith("LI|")}

    def has(a, b):
        try:
            return bool(m.bits(a, b))
        except Exception:                                 # noqa: BLE001
            return False
    mids = [f"R4_X{x}_Y{y}_N0_I{i}" for y in range(10, 28) for x in range(0, 12) for i in range(32)] + \
           [f"C4_X{x}_Y{y}_N0_I{i}" for y in range(10, 28) for x in range(1, 6) for i in range(32)]
    out, seen = [], set()
    for n in (n for n in mids if has(MID, n)):
        for (sx, sy) in sorted(anc):
            if n in seen or not (abs(sx - 3) <= 8 and 10 <= sy <= 28):
                continue
            for j in range(48):
                line = f"LOCAL_INTERCONNECT_X{sx}_Y{sy}_N0_I{j}"
                if f"LI|{j}|1|0" in li and has(n, line):
                    out.append(((sx, sy), [SRC, MID, n, line]))
                    seen.add(n)
                    break
    return out


def bit(rbf, fr):
    import routegraph as G
    c = G.cell_of(*fr)
    return int((rbf[32 + c[0] * 255 + c[1]] >> c[2]) & 1)


def main() -> int:
    res = {"forced": [], "corpus": {}}
    if "--no-fit" not in sys.argv:
        import fzreduce as R
        import rcfforce as F
        import xdev
        mk = xdev.FZ_MASKS.index("6969")
        for (sx, sy), path in continuations():
            e = (sx, sy, 16, sx, sy, 20, mk)
            job = xdev.Job("c10_016", "fz:777:" + "_".join(map(str, e)), (10, 10, 0), "vidor")
            rec = {"lab": [sx, sy], "forced path": path}
            try:
                pr = F.Project(job, R.ROOT)
                old = F.branches(pr.base_rcf)["D~input"][0][0]
                fits, rbf = pr.force_batch([("D~input", old, path, "DATAD")], want_rbf=True)
                rec["honoured"] = bool(fits and fits[0][0])
                rec["message"] = fits[0][1] if fits else ""
                rec["D~input route"] = [p for p, _d in (pr.last_routes or {}).get("D~input", [])]
                # every signal whose route takes the hop, and every signal that drives C16_X3_Y1/7 (any net may)
                rec["signals taking the hop"] = sorted(sg for sg, bl in (pr.last_routes or {}).items()
                                                       if any(any(a_ == SRC and b_ == MID for a_, b_ in zip(p_, p_[1:]))
                                                              for p_, _d in bl))
                rec["signals driving C16_X3_Y1/7"] = sorted(sg for sg, bl in (pr.last_routes or {}).items()
                                                            if any(SRC in p_ for p_, _d in bl))
                rec["cells"] = {k: bit(rbf, c) for k, c in CELLS.items()} if rbf else None
            except Exception as ex:                       # noqa: BLE001
                rec["error"] = str(ex)[:200]
            res["forced"].append(rec)
            print(rec.get("lab"), rec.get("honoured"), rec.get("cells"), "| hop taken by", rec.get("signals taking the hop"),
                  flush=True)
    import numpy as np
    cnt = collections.Counter()
    for rp in glob.glob(os.path.join(CORPUS, "*.route.json")):
        try:
            r = json.load(open(rp))
        except (OSError, ValueError):
            continue
        driven = hop = False
        for p in r.get("paths", {}).values():
            ns = [n[0] for n in p if isinstance(n, list) and n and isinstance(n[0], str)]
            driven |= SRC in ns[1:]
            hop |= any(a == SRC and b == MID for a, b in zip(ns, ns[1:]))
        if not driven:
            continue
        rbf = np.frombuffer(open(rp[:-len(".route.json")] + ".rbf", "rb").read(), dtype=np.uint8)
        key = "drives C16_X3_Y1/7 with the hop" if hop else "drives C16_X3_Y1/7 without the hop"
        cnt[(key, "builds")] += 1
        for k, c in CELLS.items():
            cnt[(key, k)] += bit(rbf, c)
    for (key, what), n in cnt.items():
        res["corpus"].setdefault(key, {})[what] = n
    json.dump(res, open(os.path.join(OUT, "c16measure.json"), "w"), indent=1)
    print(json.dumps(res["corpus"], indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
