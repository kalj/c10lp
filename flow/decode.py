#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Decoder (goal C, R5), step 1: a bitstream's LAB-line selects from the bitstream alone.

For every LAB, the cells set in its select area (frames -19..-13 and +12..+15 from its anchor, rows -66..+3; the LE
frames between hold the LEs' own cells and are left to a later step) are matched against the accepted codes for the
LAB's position class (out/measured_class.json, line selects and neighbour links; held-out codes excluded).  A code
whose cells are all set is a candidate; per LAB line the candidate with the most cells wins (codes of one mux are
distinct sets; a code inside another is the same mux's shared part), two incomparable candidates for one line are
reported as ambiguous.  Cells no chosen code explains are "unknown", as in Project X-Ray's and Prjtrellis's decoders.

  decode.py RBF                       per LAB: decoded selects and unknown cells
  decode.py --validate [N]            on N corpus builds (out/*.route.json): decoded selects against the hops
                                      Quartus routed (each must be one it used), and unknown cells
"""
from __future__ import annotations

import collections
import glob
import json
import os
import random
import re
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # the repo root
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping", "hwtests")]
import basegen as B  # noqa: E402
import muxanalyse as MA  # noqa: E402
import muxenum as ME  # noqa: E402

OUT = os.path.join(HERE, "out")
CORPUS = os.path.expanduser(os.environ.get("C10LP_CORPUS", OUT))
SEL = ((-19, -13), (12, 15))                             # select frames, relative to a LAB's anchor


class Decoder:
    def __init__(self):
        self.anc = {(x, y): (f0, l0) for (x, y), f0, l0 in B.labs()}
        self.zero = open(os.path.join(OUT, "lo_quartus_0000.rbf"), "rb").read()
        cls = json.load(open(os.path.join(OUT, "measured_class.json")))
        hp = os.path.join(OUT, "measured_class_hold.json")
        for k in (json.load(open(hp)) if os.path.exists(hp) else {}):
            cls.pop(k, None)
        self.bycls = collections.defaultdict(list)       # class -> [(relkey, line, code)]
        for k, v in cls.items():
            rk, c = k.rsplit("|", 1)
            self.bycls[c].append((rk, int(rk.rsplit("|", 1)[1]), frozenset(map(tuple, v["code"]))))

    def area(self, rbf: bytes, x: int, y: int) -> frozenset:
        cells = []
        for fr in SEL:
            cells += ME.area(rbf, self.zero, x, y, self.anc, fr=fr)
        return frozenset(map(tuple, cells))

    def lab(self, rbf: bytes, x: int, y: int) -> dict:
        """{"selects": {line: (wire, code)}, "ambiguous": {line: [wires]}, "unknown": [cells]} for LAB (x, y)."""
        s = self.area(rbf, x, y)
        byline = collections.defaultdict(list)
        for rk, ln, code in self.bycls[MA.pclass(x, y)]:
            if code and code <= s:
                kind, idx, dx, dy, _ln = rk.split("|")
                byline[ln].append((f"{kind}_X{x + int(dx)}_Y{y + int(dy)}_N0_I{idx}", code))
        sel, amb = {}, {}
        for ln, cs in byline.items():
            top = [c for c in cs if not any(c[1] < d[1] for d in cs)]       # not inside another candidate
            if len({c[1] for c in top}) == 1:
                sel[ln] = top[0]
            else:
                amb[ln] = sorted(w for w, _c in top)
        explained = frozenset().union(*(c for _w, c in sel.values())) if sel else frozenset()
        return {"selects": sel, "ambiguous": amb, "unknown": sorted(s - explained)}

    def decode(self, rbf: bytes) -> dict:
        return {xy: self.lab(rbf, *xy) for xy in sorted(self.anc)}


def routed_selects(route: dict) -> set:
    """(wire, line) hops into LAB lines that Quartus routed, from a corpus build's route.json."""
    out = set()
    for path in route.get("paths", {}).values():
        nodes = [n[0] for n in path if isinstance(n, list) and n and isinstance(n[0], str)]
        for a, b in zip(nodes, nodes[1:]):
            if b.startswith("LOCAL_INTERCONNECT") and a.startswith(("R4_", "C4_", "LE_BUFFER")):
                out.add((a, b))
    return out


def validate(n: int) -> int:
    d = Decoder()
    files = sorted(glob.glob(os.path.join(CORPUS, "*.route.json")))
    random.Random(1).shuffle(files)
    st, unk_labs, ex = collections.Counter(), collections.Counter(), []
    done = 0
    for f in files:
        if done >= n:
            break
        rbfp = f.replace(".route.json", ".rbf")
        if not os.path.exists(rbfp):
            continue
        rbf, rs = open(rbfp, "rb").read(), routed_selects(json.load(open(f)))
        labs = {tuple(map(int, re.match(r"LOCAL_INTERCONNECT_X(\d+)_Y(\d+)", b).groups())) for _a, b in rs}
        for xy in sorted(labs & set(d.anc)):
            r = d.lab(rbf, *xy)
            used = {(a, int(b.rsplit("_I", 1)[1])) for a, b in rs
                    if b.startswith(f"LOCAL_INTERCONNECT_X{xy[0]}_Y{xy[1]}_")}
            # complete LABs: every select Quartus routed into it is in the table (our own certified files are so:
            # every bit from a table code); a source outside the table can contain a tabled code of its line
            pc = MA.pclass(*xy)
            tab = {rk for rk, _l, _c in d.bycls[pc]}
            complete = all(MA.relkey(w, f"LOCAL_INTERCONNECT_X{xy[0]}_Y{xy[1]}_N0_I{ln}") in tab for w, ln in used)
            st["complete LABs" if complete else "incomplete LABs"] += 1
            if complete:
                dec = {(w, ln) for ln, (w, _c) in r["selects"].items()}
                st["complete: decoded = routed" if dec == used else "COMPLETE: DECODED != ROUTED"] += 1
                st["complete: LABs with unknown cells"] += bool(r["unknown"])
                if dec != used and len(ex) < 8:
                    ex.append(("complete", xy, sorted(dec - used), sorted(used - dec)))
            for ln, (w, _c) in r["selects"].items():
                ok = (w, ln) in used
                st["decoded, Quartus routed it" if ok else "DECODED, NOT ROUTED (false)"] += 1
                if not ok and len(ex) < 5:
                    ex.append((xy, w, ln, sorted(u for u in used if u[1] == ln)))
            dec = {(w, ln) for ln, (w, _c) in r["selects"].items()}
            for w, ln in used - dec:
                k = f"{MA.relkey(w, f'LOCAL_INTERCONNECT_X{xy[0]}_Y{xy[1]}_N0_I{ln}')}|{MA.pclass(*xy)}"
                known = any(rk == k.rsplit("|", 1)[0] for rk, _l, _c in d.bycls[MA.pclass(*xy)])
                st["routed, in the table, not decoded" if known else "routed, not in the table"] += 1
            st["ambiguous lines"] += len(r["ambiguous"])
            unk_labs[min(len(r["unknown"]), 5)] += 1
        done += 1
    print(f"{done} corpus builds:", dict(st))
    print("LABs by unknown select-area cells (5 = 5+):", dict(sorted(unk_labs.items())))
    for e in ex:
        print("  false:", e)
    return 0


def main() -> int:
    a = sys.argv[1:]
    if a and a[0] == "--validate":
        return validate(int(a[1]) if len(a) > 1 else 50)
    if not a:
        raise SystemExit(__doc__)
    d = Decoder()
    res = d.decode(open(a[0], "rb").read())
    for xy, r in res.items():
        if r["selects"] or r["unknown"]:
            print(f"X{xy[0]}Y{xy[1]}: {len(r['selects'])} selects, {len(r['ambiguous'])} ambiguous, "
                  f"{len(r['unknown'])} unknown cells")
    return 0


if __name__ == "__main__":
    sys.exit(main())
