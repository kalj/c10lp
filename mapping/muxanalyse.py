#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""R2 analysis of out/muxenum.json (goal C): measured LAB-line select codes.

A probe's cells in the target LAB's area are: the target LE's own cells (configuration and input mux: its rows,
frames >= -12; removed by geometry), the select code of the probed (wire, line), and background (other nets of the
base, fixed by the .rcf, hence the same in every probe of that base and target).  Background = select-zone cells
common to all honoured probes of the target in the base, when they span at least 2 lines; code = the rest.
Checks: equal to the switch model's code; equal across bases, LE slots and target LABs of the same class.
Output: out/muxcodes.json {"(wire kind, index, dx, dy)|line|Y mod 4|X mod 8": [codes seen]}.

  muxanalyse.py
"""
import collections
import json
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping", "hwtests")]
import basegen as B  # noqa: E402
import lutpos  # noqa: E402
import switchmodel as S  # noqa: E402

OUT = os.path.join(HERE, "out")


def main() -> int:
    m = S.Model()
    anc = {(x, y): (f0, l0) for (x, y), f0, l0 in B.labs()}

    def le_zone(t, n):
        c = lutpos._predict_phys(t[0], t[1], n)
        rows = {ci[1] + lutpos.PLANE_START[ci[2]] - anc[t][1] for ci in c}
        # the LUT's rows; an odd LE's input-mux cells sit 2 rows lower (flow/asm.py lut_input: col - 2 if odd)
        return min(rows) - (2 if (n // 2) % 2 else 0), max(rows)

    r = json.load(open(os.path.join(OUT, "muxenum.json")))
    res, codes, ex = collections.Counter(), collections.defaultdict(list), []
    for e in r.values():
        ds = e.get("dslot", 0)
        per_t = collections.defaultdict(list)
        for k, v in e.get("probes", {}).items():
            if v["honoured"] and v["cells"] is not None:
                w, L = k.split("->")
                t = (int(L.split("_X")[1].split("_")[0]), int(L.split("_Y")[1].split("_")[0]))
                lo, hi = le_zone(t, ds)
                s = frozenset(tuple(c) for c in v["cells"] if not (lo <= c[1] <= hi and -12 <= c[0] <= 8))
                per_t[t].append((w, L, s))
        for t, ps in per_t.items():
            # background only from >= 3 probes on different lines (not the base's own route: a two-stage cell it
            # shares with a probe was absorbed, X8Y4 line 20's (-16, -20) in two bases)
            samples = [s for _w, _L, s in ps]
            if len({L for _w, L, _s in ps}) < 3:
                res["fewer than 3 lines (no background)"] += len(ps)
                continue
            bg = frozenset.intersection(*samples)
            f0, l0 = anc[t]
            for w, L, s in ps:
                code = s - bg
                b = m.bits(w, L)
                pred = frozenset((f - f0, i + lutpos.PLANE_START[p] - l0) for f, i, p in b) if b else None
                res["no model code" if pred is None else "exactly the model" if pred == code else "differs"] += 1
                if pred is not None and pred != code and len(ex) < 6:
                    ex.append((f"{w}->{L}"[:64], "extra", sorted(code - pred), "missing", sorted(pred - code)))
                pw = (w.split("_X")[0], int(w.rsplit("_I", 1)[1]), int(w.split("_X")[1].split("_")[0]) - t[0],
                      int(w.split("_Y")[1].split("_")[0]) - t[1])
                codes[f"{pw}|{int(L.rsplit('_I', 1)[1])}|{t[1] % 4}|{t[0] % 8}"].append(sorted(code))
    print(dict(res))
    many = {k: v for k, v in codes.items() if len(v) > 1}
    same = sum(1 for v in many.values() if all(x == v[0] for x in v))
    print(f"codes measured more than once: {len(many)}, identical every time: {same}")
    for x in ex:
        print("  ", x)
    json.dump(codes, open(os.path.join(OUT, "muxcodes.json"), "w"), separators=(",", ":"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
