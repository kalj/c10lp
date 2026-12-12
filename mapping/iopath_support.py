#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""How each released pin-path code (out/measured_iopath.json) is supported apart from correlation (issue #8).

For each code: the corpus builds that route the hop, and whether they continue from v through one hop only (a fixed
path: correlation can't tell this hop's cells from the next hop's, issue #8 / V7).  Support besides correlation:
  - "measured directly": forced routes (out/issue26_verdicts.json, c16measure / forcemeasure / measurehop);
  - "Quartus-identical build": the cross-checked lock reference routes it;
  - "switch model agrees": the switch model without the correlation table gives the same cells;
  - "re-derived without CRC": the sharing-robust re-check confirmed it (out/issue26_verdicts.json);
  - none of these.
  iopath_support.py                   -> out/iopath_support.json
"""
import collections
import glob
import json
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping")]
OUT = os.path.join(HERE, "out")
CORPUS = os.environ.get("C10LP_CORPUS", os.path.expanduser("~/.cache/c10lp-corpus"))


def main() -> int:
    import lutpos
    import switchmodel as S
    t = json.load(open(os.path.join(OUT, "measured_iopath.json")))
    v26 = json.load(open(os.path.join(OUT, "issue26_verdicts.json")))
    strict = set(json.load(open(os.path.join(OUT, "strict_switches.json"))))
    m = S.Model()
    m._iop = {}                                          # the model without the correlation table
    succ = collections.defaultdict(collections.Counter)
    npos = collections.Counter()
    hops = {tuple(k.split("->")) for k in t}
    for rp in glob.glob(os.path.join(CORPUS, "*.route.json")):
        try:
            r = json.load(open(rp))
        except (OSError, ValueError):
            continue
        seen = set()
        for p in r.get("paths", {}).values():
            ns = [n[0] for n in p if isinstance(n, list) and n and isinstance(n[0], str)]
            for i in range(len(ns) - 1):
                h = (ns[i], ns[i + 1])
                if h in hops and h not in seen:
                    seen.add(h)
                    npos[h] += 1
                    succ[h][ns[i + 2] if i + 2 < len(ns) else "(end)"] += 1
    out, cnt = {}, collections.Counter()
    for k, e in t.items():
        h = tuple(k.split("->"))
        fixed = len(succ[h]) <= 1
        sup = []
        st = (v26.get(k) or {}).get("status", "")
        if "measured directly" in st or k in ("C16_X3_Y1_N0_I7->C16_X3_Y12_N0_I0", "R24_X5_Y22_N0_I0->C4_X19_Y23_N0_I9") \
                or "measured" in e.get("source", ""):
            sup.append("measured directly")
        if "lock build" in st or "lock build" in e.get("source", ""):
            sup.append("Quartus-identical build")
        try:
            mc = m.bits(*h) or []
        except Exception:                                 # noqa: BLE001
            mc = []
        if sorted((f, i + lutpos.PLANE_START[p]) for f, i, p in mc) == sorted(map(tuple, e["cells"])):
            sup.append("switch model agrees")
        if st.startswith("re-derived"):
            sup.append("re-derived without CRC")
        out[k] = {"strict": k in strict, "builds": npos[h], "fixed path": fixed, "support": sup}
        cnt[("strict" if k in strict else "not strict", "fixed path" if fixed else "varied", sup[0] if sup else "correlation only")] += 1
    json.dump(out, open(os.path.join(OUT, "iopath_support.json"), "w"), indent=1)
    for k, n in sorted(cnt.items()):
        print(n, k)
    return 0


if __name__ == "__main__":
    sys.exit(main())
