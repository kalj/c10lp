#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#98 (F1), Kepler's condition 1: the carry-in select of every LE that takes the carry, per position, in Quartus's
pinned chain builds (lib/xdev.py chainx / chainy / chainz).

The sum's c-input select is the LE's two frame -1 cells ('used' and 'feedback', docs/RESULTS.md "Arithmetic mode"):
carry-in only when both are clear. For each build: every LE with a carry input (not the chain start, not a cut link,
not an arithc LE whose sum takes datac) is read; the summary counts (used, feedback) per position class, column, row,
LE parity and plane-boundary LE, and lists every exception.

  carrysel.py DIR [--write]     DIR: the builds (batch*.json metadata + their .rbf); --write: out/carry_select.json
"""
import collections
import glob
import json
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping")]


def main() -> int:
    import lutpos
    import routegraph as G
    from indegree import pclass
    d = sys.argv[1]
    by = collections.defaultdict(collections.Counter)
    exc, nb = [], 0
    for bj in sorted(glob.glob(os.path.join(d, "batch*.json"))):
        for nm, m in json.load(open(bj)).items():
            p = m["design"].split(":")
            rp = os.path.join(d, nm + ".rbf")
            if not m.get("ok") or p[0] not in ("chainx", "chainy", "chainz") or not os.path.exists(rp):
                continue
            if p[0] == "chainx" and p[1] == "plain":
                continue
            rbf = open(rp, "rb").read()
            nb += 1
            if p[0] == "chainx":
                mode, dy, ms, brk = p[1], int(p[2]), p[3].split("-"), -1
            else:
                mode, dy, brk, ms = "arith", int(p[1]), int(p[2]), p[3].split("-")
            ck = int(mode[7:] if mode.startswith("arithcd") else mode[6:]) if mode.startswith("arithc") else -1
            x, y, n0 = m["loc"]
            for i in range(1, len(ms)):
                if i in (brk, ck):
                    continue
                k = n0 // 2 + i
                yy, n = y + dy * (k // 16), 2 * (k % 16)
                g0, glo, gbit = lutpos.le_base(lutpos._predict_phys(x, yy, n))
                odd = (n // 2) % 2
                cells = [G.cell_of(g0 - 1, glo + o + lutpos.PLANE_START[gbit]) for o in ((1, 0) if odd else (0, 1))]
                v = "".join(str(rbf[32 + c[0] * 255 + c[1]] >> c[2] & 1) for c in cells)
                for key in (f"class {pclass(x, yy).split()[0]}", f"column X{x}", f"row Y{yy}", f"parity {odd}",
                            "plane boundary" if glo + 1 >= 253 else "inside a plane"):
                    by[key][v] += 1
                if v != "00":
                    exc.append([nm, i, [x, yy, n], v])
    out = {"_what": "#98 condition 1: (used, feedback) select cells of every LE taking the carry in Quartus's pinned chain "
                    "builds (mapping/carrysel.py); '00' = carry-in. Builds: " + str(nb),
           "counts": {k: dict(v) for k, v in sorted(by.items())}, "exceptions": exc}
    tot = sum(by["parity 0"].values()) + sum(by["parity 1"].values())
    print(f"{nb} builds, {tot} LEs taking the carry; exceptions {len(exc)}; columns {sum(1 for k in by if k.startswith('column'))}, "
          f"rows {sum(1 for k in by if k.startswith('row'))}, plane-boundary LEs {sum(by['plane boundary'].values())}")
    if "--write" in sys.argv:
        json.dump(out, open(os.path.join(HERE, "out", "carry_select.json"), "w"), indent=1)
    return 1 if exc else 0


if __name__ == "__main__":
    sys.exit(main())
