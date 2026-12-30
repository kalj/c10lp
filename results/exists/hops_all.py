#!/usr/bin/env python3
"""Existence record for the exact-hop gate (coordinator 2026-12-30): every hop "u->v" routed (consecutive path nodes)
in any build record on benny, and every hop honoured when forced (route.json "forced": {hop: true}) but never routed.
Records: c10lp/out/fuzz_corpus and every worktree's out/*builds* / out/fuzz* directory (as own77/unobs/check.py).
Hop names only. Output: hops.json.gz"""
import json, os, sys, glob, gzip, collections
from multiprocessing import Pool
W = "/home/kalle/claude-c10lp-workdir"
def files():
    dirs = [W + "/c10lp/out/fuzz_corpus"] + sorted(d for d in glob.glob(W + "/*/out/*builds*") + glob.glob(W + "/*/out/fuzz*") if os.path.isdir(d) and not d.endswith("fuzz_corpus"))
    out = []
    for d in dirs:
        for r, _ds, fs in os.walk(d):
            out += [(d, os.path.join(r, f)) for f in fs if f.endswith(".route.json")]
    return out
def work(fs):
    routed, hon, refused = set(), set(), set(); n = collections.Counter(); bad = 0
    for d, f in fs:
        try: rj = json.load(open(f))
        except (OSError, ValueError): bad += 1; continue
        n[d] += 1
        for p in (rj.get("paths") or {}).values():
            ns = [x[0] for x in p if isinstance(x, list) and x and isinstance(x[0], str)]
            routed.update(f"{a}->{b}" for a, b in zip(ns, ns[1:]))
        fo = rj.get("forced") or {}
        if isinstance(fo, dict):
            for h, ok in fo.items():
                (hon if ok is True else refused).add(h)
    return routed, hon, refused, n, bad
if __name__ == "__main__":
    fs = files(); print(len(fs), "records", flush=True)
    R, H, X, N, B = set(), set(), set(), collections.Counter(), 0
    with Pool(int(sys.argv[1]) if len(sys.argv) > 1 else 4) as p:
        for r, h, x, n, b in p.imap_unordered(work, [fs[i::512] for i in range(512)]):
            R |= r; H |= h; X |= x; N.update(n); B += b
    hon_only = sorted(H - R)
    src = {os.path.relpath(d, W): c for d, c in sorted(N.items())}
    out = {"_what": "Exact hops Quartus is recorded using, from every build record on benny (2026-12-30): 'routed' = "
                    "consecutive nodes of a routed path in a .route.json; 'honoured' = forced (route.json 'forced': "
                    "{hop: true}) and honoured but never routed as a path pair. Hop names only, no bits. Records: "
                    f"{sum(N.values())} .route.json files (unreadable skipped: {B}); per directory in 'sources'. "
                    "Script: hops_all.py (results/exists).",
           "routed": sorted(R), "honoured": hon_only, "sources": src}
    json.dump(out, gzip.open("hops.json.gz", "wt"))
    print(f"records {sum(N.values())} (unreadable {B}); routed {len(R)}; honoured-not-routed {len(hon_only)}; "
          f"forced and never honoured (not in the file) {len(X - H - R)}; dirs {len(src)}")
