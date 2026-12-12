#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Measure a hop on a pin path directly (generalises mapping/c16measure.py; issue #25).

Part 1 (Quartus fits): one-net fz designs (source LE N16 in a LAB, mask 6969) whose pin signal SIGNAL (e.g. D~input)
is forced along PREFIX + [u, v, X, line]: X a first hop out of v and `line` a local line of the source LE's LAB feeding
DATAD at an even slot, one LAB per distinct X (found with the switch model).  Per build: honoured or not, which signals'
routes take u -> v, and each listed cell at its real byte (routegraph.cell_of).
Part 2 (no fit): over the Quartus corpus, the builds that drive u with and without the hop, and how often each cell is
set: a cell of the hop into u would be set without the hop too.

  forcemeasure.py --signal D~input --prefix N,N,... --hop U->V --cells F,R F,R ... [--port DATAD] [--no-fit]
                  [--out FILE]                       -> out/forcemeasure.json (default)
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


def continuations(v):
    """One (LAB, path suffix) per distinct first hop X out of v that reaches a DATAD-feeding line (even slot)."""
    import basegen as B
    import switchmodel as S
    m = S.Model()
    anc = {(x, y) for (x, y), _f, _l in B.labs()}
    dw = json.load(open(os.path.join(OUT, "limux_dw.json")))
    li = {k for k in (dw.get("codes", dw) if isinstance(dw, dict) else dw) if k.startswith("LI|")}
    pv = (lambda p: (int(p.split("_X")[1].split("_")[0]), int(p.split("_Y")[1].split("_")[0])))(v)

    def has(a, b):
        try:
            return bool(m.bits(a, b))
        except Exception:                                 # noqa: BLE001
            return False
    near = [(x, y) for (x, y) in anc if abs(x - pv[0]) <= 8 and abs(y - pv[1]) <= 8]
    mids = [f"{k}_X{x}_Y{y}_N0_I{i}" for k in ("R4", "C4") for (x, y) in near for i in range(32)]
    out, seen = [], set()
    # v itself may feed a line directly
    for (sx, sy) in sorted(near):
        for j in range(48):
            line = f"LOCAL_INTERCONNECT_X{sx}_Y{sy}_N0_I{j}"
            if f"LI|{j}|1|0" in li and has(v, line):
                out.append(((sx, sy), [line]))
                break
    for n in (n for n in mids if has(v, n)):
        for (sx, sy) in sorted(near):
            if n in seen:
                break
            for j in range(48):
                line = f"LOCAL_INTERCONNECT_X{sx}_Y{sy}_N0_I{j}"
                if f"LI|{j}|1|0" in li and has(n, line):
                    out.append(((sx, sy), [n, line]))
                    seen.add(n)
                    break
    return out


def bit(rbf, fr):
    import routegraph as G
    c = G.cell_of(*fr)
    return int((rbf[32 + c[0] * 255 + c[1]] >> c[2]) & 1)


def main() -> int:
    a = sys.argv[1:]
    sig = a[a.index("--signal") + 1]
    prefix = [n for n in a[a.index("--prefix") + 1].split(",") if n]
    u, v = a[a.index("--hop") + 1].split("->")
    i = a.index("--cells") + 1
    cells = []
    while i < len(a) and not a[i].startswith("--"):
        f, r = a[i].split(",")
        cells.append((int(f), int(r)))
        i += 1
    port = a[a.index("--port") + 1] if "--port" in a else "DATAD"
    dst = a[a.index("--out") + 1] if "--out" in a else os.path.join(OUT, "forcemeasure.json")
    res = {"signal": sig, "hop": f"{u}->{v}", "cells": cells, "forced": [], "corpus": {}}
    if "--no-fit" not in a:
        import fzreduce as R
        import rcfforce as F
        import xdev
        mk = xdev.FZ_MASKS.index("6969")
        for (sx, sy), suffix in continuations(v):
            path = prefix + [u, v] + suffix
            e = (sx, sy, 16, sx, sy, 20, mk)
            job = xdev.Job("c10_016", "fz:778:" + "_".join(map(str, e)), (10, 10, 0), "vidor")
            rec = {"lab": [sx, sy], "forced path": path}
            try:
                pr = F.Project(job, R.ROOT)
                old = F.branches(pr.base_rcf)[sig][0][0]
                fits, rbf = pr.force_batch([(sig, old, path, port)], want_rbf=True)
                routes = {s_: [p for p, _d in bl] for s_, bl in (pr.last_routes or {}).items()}
                rec["honoured"] = bool(fits and fits[0][0])
                rec["message"] = fits[0][1] if fits else ""
                rec["signals taking the hop"] = sorted(s_ for s_, ps in routes.items()
                                                       if any(any(x == u and y == v for x, y in zip(p, p[1:])) for p in ps))
                rec["cells"] = [bit(rbf, c) for c in cells] if rbf else None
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
            driven |= u in ns[1:]
            hop |= any(x == u and y == v for x, y in zip(ns, ns[1:]))
        if not driven:
            continue
        rbf = np.frombuffer(open(rp[:-len(".route.json")] + ".rbf", "rb").read(), dtype=np.uint8)
        key = "drives u with the hop" if hop else "drives u without the hop"
        cnt[(key, "builds")] += 1
        for c in cells:
            cnt[(key, str(c))] += bit(rbf, c)
    for (key, what), n in cnt.items():
        res["corpus"].setdefault(key, {})[what] = n
    json.dump(res, open(dst, "w"), indent=1)
    print(json.dumps(res["corpus"], indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
