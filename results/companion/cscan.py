#!/usr/bin/env python3
"""Companion scan (Tycho 31 Dec, after ev1's false certificate rd270156: an entry code held the cell of the only onward
switch its 30 uses ever had).  For every hop of an entry and EVERY cell of its code:
  a) onward: each switch out of the hop's destination present in ALL uses of the hop (halves A+B together);
  b) preceding: each switch into the hop's source, and each other branch out of its source, present in all uses;
  c) for each such companion: the cell in builds with the companion but not the hop, and (control) in builds where
     another source drives the destination and the companion is absent / present.
Verdict per cell and companion (n = builds with the companion but not the hop):
  own            n >= 10 and the cell set in <= 1% of them
  companion's    n >= 10 and set in >= 99%                     (the cell follows the companion: out)
  partly         n >= 10, in between                           (out)
  undecided      n < 10                                        (out, listed separately)
A cell is own only if own against every companion; a hop is "own" if every cell is, or if no switch is present in all
its uses ("own by variation").
  cscan.py HOPS.json OUT.json [--corpus DIR | --m9k] [--limit N] [--nw K] [--comp EARLIER.json]
  --comp: take each hop's companions and use count from an earlier run, and count pass 2 in THESE builds (M9K inputs:
  companions from the M9K builds, companion-alone builds from the main corpus).
HOPS.json: {hop: [[frame, byte, plane], ...]}.  Output: counts only (cell states are kept as counts)."""
import os, sys, json, re, glob, hashlib, collections, time
from concurrent.futures import ProcessPoolExecutor
A = sys.argv
HOPS = {h: [tuple(c) for c in v] for h, v in json.load(open(A[1])).items()}
OUTF = os.path.abspath(A[2])
NW = int(A[A.index("--nw") + 1]) if "--nw" in A else 12
LIMIT = int(A[A.index("--limit") + 1]) if "--limit" in A else None
SRC_, DST_ = {h: h.split("->")[0] for h in HOPS}, {h: h.split("->")[1] for h in HOPS}
if "--m9k" in A:
    W = "/home/kalle/claude-c10lp-workdir"
    _a = sys.argv; sys.argv = ["x"]; sys.path.insert(0, W + "/m9kread"); os.environ["C10LP_GOALD"] = "1"; import read1; sys.argv = _a
    os.chdir(W + "/c10lp-m9kread")
    BUILDS = []
    for d_, wk in read1.SRC:
        for f in sorted(glob.glob(d_ + "/*.route.json")): BUILDS.append((f, wk))
    def rbf_path(f, wk, d): return read1.rbf_of(f, wk, d)
else:
    CORPUS = A[A.index("--corpus") + 1] if "--corpus" in A else "/home/kalle/claude-c10lp-workdir/c10lp/out/fuzz_corpus"
    BUILDS = [(os.path.join(CORPUS, f), None) for f in sorted(os.listdir(CORPUS)) if f.endswith(".route.json")]
    def rbf_path(f, wk, d):
        p = f[:-len(".route.json")] + ".rbf"; return p if os.path.exists(p) else None
if LIMIT: BUILDS = BUILDS[:LIMIT]
def hops_of(f):
    try: d = json.load(open(f))
    except Exception: return None, None
    S = set()
    for p in (d.get("paths") or {}).values():
        ns = [n[0] for n in p if isinstance(n, list) and n and isinstance(n[0], str)]
        S.update(f"{a}->{b}" for a, b in zip(ns, ns[1:]))
    return S, d
def chunks(n):
    k = max(1, len(BUILDS) // (n * 8)); return [BUILDS[i:i + k] for i in range(0, len(BUILDS), k)]
# ---- pass 1: companions = switches present in every use
def p1(ch):
    acc = {}
    for f, wk in ch:
        S, _ = hops_of(f)
        if not S: continue
        by_src, by_dst = collections.defaultdict(set), collections.defaultdict(set)
        for y in S:
            a, b = y.split("->"); by_src[a].add(y); by_dst[b].add(y)
        for h in S & HOPS.keys():
            c = {("onward", y) for y in by_src[DST_[h]]} | {("preceding", y) for y in by_dst[SRC_[h]]} | {("branch", y) for y in by_src[SRC_[h]] if y != h}
            if h in acc: acc[h][0] += 1; acc[h][1] &= c
            else: acc[h] = [1, c]
    return acc
# ---- pass 2: cell states with the companion but not the hop; controls with another source into the destination
def p2(ch):
    rec = collections.defaultdict(lambda: [0, None])     # (h, role, c, category) -> [n, per-cell set counts]
    for f, wk in ch:
        S, d = hops_of(f)
        if not S: continue
        need = []
        drv = collections.defaultdict(set)
        for y in S: a, b = y.split("->"); drv[b].add(a)
        for c in S & COMP_OF.keys():
            for h, role in COMP_OF[c]:
                if h not in S: need.append((h, role, c, "with the companion, not the hop"))
        for dd in drv.keys() & BY_DST.keys():
            for h in BY_DST[dd]:
                if h in S or not (drv[dd] - {SRC_[h]}): continue
                for role, c in COMP[h]:
                    need.append((h, role, c, "other source into the destination, " + ("with the companion" if c in S else "no companion")))
        for h in S & COMP.keys():
            for role, c in COMP[h]: need.append((h, role, c, "with the hop"))
        if not need: continue
        rb = rbf_path(f, wk, d)
        if not rb: continue
        with open(rb, "rb") as fh: buf = fh.read()
        for h, role, c, cat in need:
            r = rec[(h, role, c, cat)]; cs = HOPS[h]
            if r[1] is None: r[1] = [0] * len(cs)
            r[0] += 1
            for i, (fr, by, pl) in enumerate(cs): r[1][i] += buf[32 + fr * 255 + by] >> pl & 1
    return dict(rec)
if __name__ == "__main__":
    t0 = time.time()
    acc = {}
    if "--comp" in A:          # (v2) companions and use counts from an earlier run (e.g. the M9K builds); pass 2 only here
        for h, e in json.load(open(A[A.index("--comp") + 1]))["hops"].items():
            if h in HOPS and e.get("uses"): acc[h] = [e["uses"], {tuple(x) for x in e.get("companions", [])}]
    else:
     with ProcessPoolExecutor(NW) as ex:
        for part in ex.map(p1, chunks(NW)):
            for h, (n, c) in part.items():
                if h in acc: acc[h][0] += n; acc[h][1] &= c
                else: acc[h] = [n, set(c)]
    t1 = time.time()
    COMP = {h: sorted((r, c) for r, c in v[1]) for h, v in acc.items() if v[1]}
    COMP_OF = collections.defaultdict(list)
    for h, cs in COMP.items():
        for r, c in cs: COMP_OF[c].append((h, r))
    BY_DST = collections.defaultdict(list)
    for h in COMP: BY_DST[DST_[h]].append(h)
    rec = {}
    with ProcessPoolExecutor(NW) as ex:      # forked after COMP / COMP_OF / BY_DST exist
        for part in ex.map(p2, chunks(NW)):
            for k, (n, s) in part.items():
                if k in rec: rec[k][0] += n; rec[k][1] = [a + b for a, b in zip(rec[k][1], s)]
                else: rec[k] = [n, list(s)]
    t2 = time.time()
    res, cnt, cellcnt = {}, collections.Counter(), collections.Counter()
    for h, cells in HOPS.items():
        n = acc.get(h, [0])[0]
        e = {"uses": n, "cells": [list(c) for c in cells]}
        if n == 0: e["verdict"] = "no uses in these builds"; cnt[e["verdict"]] += 1; res[h] = e; continue
        if h not in COMP: e["verdict"] = "own (by variation: no switch in all uses)"; cnt[e["verdict"]] += 1; res[h] = e; continue
        per = []
        for i, cell in enumerate(cells):
            vs, rows = [], []
            for role, c in COMP[h]:
                g = lambda cat: rec.get((h, role, c, cat), [0, [0] * len(cells)])
                w = g("with the companion, not the hop"); n1, k1 = w[0], w[1][i]
                v = "undecided" if n1 < 10 else "own" if k1 <= 0.01 * n1 else "companion's" if k1 >= 0.99 * n1 else "partly"
                vs.append(v)
                rows.append({"companion": c, "role": role, "verdict": v,
                             "with the hop (n, set)": [g("with the hop")[0], g("with the hop")[1][i]],
                             "with the companion, not the hop (n, set)": [n1, k1],
                             "other source, no companion (n, set)": [g("other source into the destination, no companion")[0], g("other source into the destination, no companion")[1][i]],
                             "other source, with the companion (n, set)": [g("other source into the destination, with the companion")[0], g("other source into the destination, with the companion")[1][i]]})
            cv = "companion's" if "companion's" in vs else "partly" if "partly" in vs else "undecided" if "undecided" in vs else "own"
            cellcnt[cv] += 1; per.append({"cell": list(cell), "verdict": cv, "per companion": rows})
        vv = [p["verdict"] for p in per]
        e["verdict"] = "companion's" if "companion's" in vv else "partly" if "partly" in vv else "undecided" if "undecided" in vv else "own"
        e["companions"] = [[r, c] for r, c in COMP[h]]; e["per cell"] = per
        cnt[e["verdict"]] += 1; res[h] = e
    summ = {"builds": len(BUILDS), "hops": len(HOPS), "hop verdicts": dict(cnt), "cell verdicts (hops with companions)": dict(cellcnt),
            "hops with companions": len(COMP), "companions by role": dict(collections.Counter(r for v in COMP.values() for r, _ in v)),
            "seconds (pass 1, pass 2, total)": [round(t1 - t0), round(t2 - t1), round(time.time() - t0)]}
    print(json.dumps(summ, indent=1))
    json.dump({"_what": __doc__, "summary": summ, "hops": res}, open(OUTF, "w"), indent=0)
