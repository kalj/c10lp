#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The source control for iopcheck's hop-specific candidates (issue #26): a candidate set in every build that routes
u -> v and not when another source drives v may still belong to u's use (e.g. the source LE's configuration) rather than
to the hop.  Over the corpus builds that use u but route it to other targets only, count how often each candidate is
set: set in (nearly) all of them = u's use, not the hop.

  iopcheck_ucontrol.py RESULT.json          (an iopcheck output, e.g. out/iopcheck_rederived_wide.json)
                                            -> out/iopcheck_ucontrol.json
"""
import collections
import glob
import json
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, "lib")]
CORPUS = os.environ.get("C10LP_CORPUS", os.path.expanduser("~/.cache/c10lp-corpus"))


def main() -> int:
    import numpy as np
    import routegraph as G
    r = json.load(open(sys.argv[1]))
    want = {}
    for k, e in r.items():
        spec = [tuple(c) for c, n in zip(e["candidate missing cells"], e["candidates set in negatives"]) if n < e["negatives"]]
        if spec:
            want[k] = spec
    us = collections.defaultdict(list)
    for k in want:
        us[k.split("->")[0]].append(k)
    ctrl = {k: [0, collections.Counter()] for k in want}
    for rp in glob.glob(os.path.join(CORPUS, "*.route.json")):
        try:
            rt = json.load(open(rp))
        except (OSError, ValueError):
            continue
        edges = set()
        for p in rt.get("paths", {}).values():
            ns = [n[0] for n in p if isinstance(n, list) and n and isinstance(n[0], str)]
            edges |= set(zip(ns, ns[1:]))
        rbf = None
        for u, ks in us.items():
            outs = {b for a, b in edges if a == u}
            for k in ks:
                v = k.split("->")[1]
                if outs and v not in outs:
                    if rbf is None:
                        rbf = np.frombuffer(open(rp[:-len(".route.json")] + ".rbf", "rb").read(), dtype=np.uint8)
                    ctrl[k][0] += 1
                    for c in want[k]:
                        f = G.cell_of(*c)
                        ctrl[k][1][c] += int((rbf[32 + f[0] * 255 + f[1]] >> f[2]) & 1)
    out = {k: {"builds using u without v": n, "candidates set there": {str(c): cnt[c] for c in want[k]}}
           for k, (n, cnt) in ctrl.items()}
    json.dump(out, open(os.path.join(HERE, "out", "iopcheck_ucontrol.json"), "w"), indent=1)
    for k, e in out.items():
        print(f"{k}: u without v in {e['builds using u without v']} builds; " + ", ".join(f"{c} {n}" for c, n in e["candidates set there"].items()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
