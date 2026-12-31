#!/usr/bin/env python3
"""Verdicts v2 for cscan.py output (Tycho's definition): per cell and companion, n = builds with the companion but not the
hop, k = cell set there.  own: the cell is CLEAR in >= 10 of them (a configuration cell of the companion would be set
every time the companion is used).  companion's: n >= 10 and set in all.  undecided: otherwise (fewer than 10 clear
builds, not set in all).  Cell: own only if own against every companion; hop: own if every cell is.
  verdict2.py CSCAN.json OUT.json"""
import sys, json, collections
d = json.load(open(sys.argv[1])); cnt = collections.Counter(); cc = collections.Counter()
for h, e in d["hops"].items():
    if "per cell" not in e: cnt[e["verdict"]] += 1; continue
    for p in e["per cell"]:
        vs = []
        for r in p["per companion"]:
            n, k = r["with the companion, not the hop (n, set)"]
            r["verdict v2"] = "own" if n - k >= 10 else "companion's" if n >= 10 and k == n else "undecided"; vs.append(r["verdict v2"])
        p["verdict v2"] = "companion's" if "companion's" in vs else "undecided" if "undecided" in vs else "own"; cc[p["verdict v2"]] += 1
    vv = [p["verdict v2"] for p in e["per cell"]]
    e["verdict v2"] = "companion's" if "companion's" in vv else "undecided" if "undecided" in vv else "own"; cnt[e["verdict v2"]] += 1
d["summary v2"] = {"hop verdicts": dict(cnt), "cell verdicts (hops with companions)": dict(cc), "_rule": __doc__.split("\n  verdict2")[0]}
print(json.dumps(d["summary v2"]["hop verdicts"]), json.dumps(cc))
json.dump(d, open(sys.argv[2], "w"), indent=0)
