#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Independent check of measured block-route codes (#106, F2 step 1) before any of them enters the table.

Reads only data and imports nothing from the main flow:
  CODES.json        {"<src>-><dst>": {"uses": n, "cells": [[frame, byte, plane], ...]}, ...}   (mapping/m9kcodes.py)
  TABLE.jsonl.gz    the routing table exported by checks/own77/export_bits.py (one line per PIP: bits, status)

  python3 route_codes.py CODES.json[,MORE.json] TABLE.jsonl.gz [--min-uses 5] [--block-columns 13,25] [--json OUT]

A block hop is one whose source or destination is an M4K_* node, or a LOCAL_INTERCONNECT node in a block column
(--block-columns, default 13,25: the block's own local lines, where most hops into the block end; benny on #106);
that node's X, Y is the hop's site (an M4K_* node first, else the destination, else the source).
Its kind is (source kind, source index, destination kind, destination index, dx, dy), dx / dy = the other end's
position relative to the site.  Hops of one kind at different sites are the same switch of the block's pattern.

Findings
  C1 site differs       a kind's code, relative to its anchor, is not the kind's most common one at this site.
                        Anchor: the lowest cell of the table's PIPs into the same destination ("table"); where the
                        table has none (inputs of the block), the code's own lowest cell ("shape": only the code's
                        shape is compared, not where it sits).
  C2 shared cell        a code cell is also a code bit of a table PIP into a DIFFERENT destination (certified or not,
                        stated), or of a block hop into a different destination.  Within one destination's mux,
                        sharing is normal and not reported.
  C3 size               the code has no cell, or more or fewer cells than is most common for its destination kind.
  C4 few uses           fewer uses than --min-uses: not converged; left out of C1 and C5 and of the "common" codes.
  C5 same code          two sources into one destination have the same code: the mux could not tell them apart.
  C6 far from anchor    with a table anchor: a code cell more than FAR_F frames or FAR_B rows from it
                        (a code measured at, or copied to, the wrong place).
The summary names the position classes: for every kind with more than one relative code, which sites have which;
and per site, in how many kinds it deviates.  These are flags for the measurement, not certificates.
"""
import collections
import gzip
import json
import re
import sys

FAR_F, FAR_B = 12, 40
# Row space (lib/lutpos.py's docstring and PLANE_START, copied as data): a cell's position along the column is
# byte + PLANE_START[plane]; planes 7..5 are 251 bytes long, 4..1 are 252.  Byte 252 of plane p and byte 2 of plane
# p - 1 are therefore neighbours.  Codes are compared as (frame, row) so that a code straddling a plane boundary has
# the same shape as its class (30 Dec: comparing byte and plane apart counted six such codes as deviating, wrongly).
PLANE_START = {7: 0, 6: 251, 5: 502, 4: 753, 3: 1005, 2: 1257, 1: 1509, 0: 1761}


def fr(b):
    return (b[0], b[1] + PLANE_START[b[2]])
COLS = {13, 25}
NAME = re.compile(r"^(.*)_X(\d+)_Y(\d+)_N(\d+)_I(\d+)$")


def parse(n):
    m = NAME.match(n)
    if not m:
        return None
    return m.group(1), int(m.group(2)), int(m.group(3)), int(m.group(5))


def load_table(path):
    own = collections.defaultdict(list)                 # cell -> [(pip, dst, certified)]
    lo = {}                                             # dst -> lowest cell of its PIPs' codes
    for line in gzip.open(path, "rt"):
        r = json.loads(line)
        d = r["pip"].split("->")[1]
        for b in r["bits"] or ():
            b = tuple(b)
            own[b].append((r["pip"], d, not r["status"].startswith("not")))
            if d not in lo or fr(b) < fr(lo[d]):
                lo[d] = b
    return own, lo


def kind_site(hop):
    u, v = hop.split("->")
    pu, pv = parse(u), parse(v)
    if not pu or not pv:
        return None
    own_line = lambda p: p[0] == "LOCAL_INTERCONNECT" and p[1] in COLS  # noqa: E731
    if pu[0].startswith("M4K"):
        site, other = pu, pv
    elif pv[0].startswith("M4K") or own_line(pv):
        site, other = pv, pu
    elif own_line(pu):
        site, other = pu, pv
    else:
        return None
    return (pu[0], pu[3], pv[0], pv[3], other[1] - site[1], other[2] - site[2]), (site[1], site[2])


def run(codes, own, lo, min_uses=5):
    f = collections.defaultdict(list)
    rel = collections.defaultdict(dict)                 # kind -> site -> (anchor type, relative code)
    by_dst = collections.defaultdict(list)
    sizes = collections.defaultdict(collections.Counter)
    block_own = collections.defaultdict(set)            # cell -> destinations of block hops with it
    for h, c in codes.items():
        for b in c["cells"]:
            block_own[tuple(b)].add(h.split("->")[1])
    for h, c in sorted(codes.items()):
        ks = kind_site(h)
        if not ks:
            f["not a block hop"].append(h)
            continue
        kind, site = ks
        v = h.split("->")[1]
        cells = sorted(map(tuple, c["cells"]), key=fr)
        few = c["uses"] < min_uses
        if few:
            f["C4 few uses"].append([h, c["uses"]])
        else:
            sizes[kind[2]][len(cells)] += 1
            by_dst[v].append((h, tuple(cells)))
        for b in cells:
            o = sorted({(p, cert) for p, d, cert in own.get(b, ()) if d != v})
            if o:
                f["C2 shared cell"].append({"hop": h, "cell": list(b), "table PIPs": len(o),
                                            "certified": sum(x[1] for x in o), "e.g.": o[0][0]})
            o2 = sorted(block_own[b] - {v})
            if o2:
                f["C2 shared cell"].append({"hop": h, "cell": list(b), "block hops into": o2[:3]})
        if few or not cells:
            if not cells and not few:
                f["C3 size"].append([h, 0, "no cell"])
            continue
        a = lo.get(v)
        if a:
            if any(abs(b[0] - a[0]) > FAR_F or abs(fr(b)[1] - fr(a)[1]) > FAR_B for b in cells):
                f["C6 far from anchor"].append([h, [list(b) for b in cells], list(a)])
            rel[kind][site] = ("table", tuple((b[0] - a[0], fr(b)[1] - fr(a)[1]) for b in cells))
        else:
            a = cells[0]
            rel[kind][site] = ("shape", tuple((b[0] - a[0], fr(b)[1] - fr(a)[1]) for b in cells))
    for h, c in sorted(codes.items()):
        ks = kind_site(h)
        if ks and c["uses"] >= min_uses and c["cells"]:
            common = sizes[ks[0][2]].most_common(1)[0][0]
            if len(c["cells"]) != common:
                f["C3 size"].append([h, len(c["cells"]), f"usual for {ks[0][2]}: {common}"])
    for v, hs in by_dst.items():
        seen = {}
        for h, cells in hs:
            if cells and cells in seen:
                f["C5 same code"].append([seen[cells], h])
            seen.setdefault(cells, h)
    classes = {}
    dev = collections.Counter()
    one = 0
    split = {}
    for kind, sites in rel.items():                     # a table-anchored code and a shape-only one are not comparable
        for s_, (t, c_) in sites.items():               # (first run on real codes, 30 Dec: they were counted as differing)
            split.setdefault(kind + (t,), {})[s_] = (t, c_)
    for kind, sites in split.items():
        cnt = collections.Counter(sites.values())
        if len(cnt) == 1:
            one += 1
            continue
        common = cnt.most_common(1)[0][0]
        k = "|".join(map(str, kind))
        classes[k] = {str(code): sorted(f"X{s[0]}_Y{s[1]}" for s, c in sites.items() if c == code) for code in cnt}
        for s, c in sites.items():
            if c != common:
                dev[f"X{s[0]}_Y{s[1]}"] += 1
                f["C1 site differs"].append([k, f"X{s[0]}_Y{s[1]}", c[0], list(map(list, c[1]))])
    return {"counts": {**{k: len(v) for k, v in f.items()}, "hops": len(codes), "kinds measured": len(split),
                       "kinds with one code at every measured site": one,
                       "kinds measured at one site only": sum(1 for s in split.values() if len(s) == 1),
                       "kinds anchored by shape only": sum(1 for k in split if k[-1] == "shape")},
            "sites by number of deviating kinds": dict(dev.most_common()),
            "rows by number of deviations": dict(collections.Counter(
                {y: sum(n for s, n in dev.items() if s.endswith(f"_Y{y}")) for y in {s.split('_Y')[1] for s in dev}}).most_common()),
            "position classes": classes, "findings": dict(f)}


if __name__ == "__main__":
    a = sys.argv[1:]
    js = a.pop(a.index("--json") + 1) if "--json" in a else None
    mu = int(a.pop(a.index("--min-uses") + 1)) if "--min-uses" in a else 5
    if "--block-columns" in a:
        COLS.clear()
        COLS.update(int(x) for x in a.pop(a.index("--block-columns") + 1).split(","))
    a = [x for x in a if not x.startswith("--")]
    own, lo = load_table(a[1])
    codes = {}
    for p in a[0].split(","):
        codes.update(json.load(open(p)))
    r = run(codes, own, lo, mu)
    for k, v in r["counts"].items():
        print(f"{v:7d}  {k}")
    print("sites by number of deviating kinds:", dict(list(r["sites by number of deviating kinds"].items())[:12]))
    print("rows by number of deviations:", r["rows by number of deviations"])
    if js:
        json.dump(r, open(js, "w"), indent=1)
