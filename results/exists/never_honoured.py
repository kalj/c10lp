#!/usr/bin/env python3
"""Hops forced (route.json "forced": {hop: false}) in some build record on benny and never honoured nor routed in any
record (the complement of hops.json.gz's lists). Per hop: times forced and not honoured, number of distinct build
directories. Hop names only. Output: never_honoured.json.gz"""
import json, gzip, os, sys, collections
from multiprocessing import Pool
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from hops_all import files, W
def work(fs):
    refused, dirs, ok = collections.Counter(), collections.defaultdict(set), set()
    for d, f in fs:
        try: rj = json.load(open(f))
        except (OSError, ValueError): continue
        for p in (rj.get("paths") or {}).values():
            ns = [x[0] for x in p if isinstance(x, list) and x and isinstance(x[0], str)]
            ok.update(f"{a}->{b}" for a, b in zip(ns, ns[1:]))
        fo = rj.get("forced") or {}
        if isinstance(fo, dict):
            for h, v in fo.items():
                if v is True: ok.add(h)
                else: refused[h] += 1; dirs[h].add(os.path.relpath(d, W))
    return refused, dirs, ok
if __name__ == "__main__":
    fs = files(); R, D, OK = collections.Counter(), collections.defaultdict(set), set()
    with Pool(int(sys.argv[1]) if len(sys.argv) > 1 else 4) as p:
        for r, d, ok in p.imap_unordered(work, [fs[i::512] for i in range(512)]):
            R.update(r); OK |= ok
            for h, s in d.items(): D[h] |= s
    nh = {h: {"forced, not honoured": R[h], "dirs": sorted(D[h])} for h in sorted(R) if h not in OK}
    dist = collections.Counter(min(v["forced, not honoured"], 10) for v in nh.values())
    out = {"_what": "Hops forced in some build record on benny and never honoured, never routed in any record "
                    f"({len(fs)} .route.json files, 2026-12-30; the same records as hops.json.gz). Candidate refusals: a "
                    "forced hop can also fail for its path's other hops, so one failure is weak evidence. Hop names only. "
                    "Script: never_honoured.py.", "hops": nh,
           "forced count distribution (10 = 10+)": {str(k): dist[k] for k in sorted(dist)}}
    json.dump(out, gzip.open("never_honoured.json.gz", "wt"))
    print(len(fs), "records;", len(nh), "never honoured;", out["forced count distribution (10 = 10+)"])
