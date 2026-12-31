#!/usr/bin/env python3
"""Mux-block rule (Tycho 31 Dec, after ev1's false certificate rd270156): all inputs of an R4 / C4 / local-line mux sit
together.  For a hop into D, the other inputs = every other known code into D (this entry's class codes, out/entry74_codes
of c10lp-ev1, the released table m9k-run/codes/table_20dfaa0).  Each code cell must lie within 4 frames and 2 plane-aware
rows (L = byte + PLANE_START[plane]) of some cell of another input; a hop with fewer than 2 other inputs (with codes)
cannot be judged and is out.  Applies to destinations R4 / C4 / LOCAL_INTERCONNECT only (others unchanged).
  muxrule.py ENTRY_IN.json.gz ENTRY_OUT.json.gz      (an entry3e.py file: 'in' / 'thin' hops that fail become 'out')
  muxrule.py --entry74                               (check only: the entry74 codes themselves)"""
import sys, json, gzip, collections
W = "/home/kalle/claude-c10lp-workdir"
PL = {7: 0, 6: 251, 5: 502, 4: 753, 3: 1005, 2: 1257, 1: 1509, 0: 1761}
KINDS = ("R4", "C4", "LOCAL_INTERCONNECT")
def L(c): return (int(c[0]), int(c[1]) + PL[int(c[2])])
E74 = {h: v for h, v in json.load(open(W + "/c10lp-ev1/out/entry74_codes.json")).items() if "->" in h}
TAB = {}
for l in gzip.open(W + "/m9k-run/codes/table_20dfaa0.jsonl.gz", "rt"):
    r = json.loads(l)
    if r["bits"]: TAB[r["pip"]] = r["bits"]
def check(codes):
    """codes: hop -> cells; returns hop -> (verdict, detail) for hops into R4/C4/LI."""
    byd = collections.defaultdict(dict)
    for src in (TAB, E74, codes):
        for h, cs in src.items():
            if cs: byd[h.split("->")[1]][h] = [L(c) for c in cs]
    out = {}
    for h, cs in codes.items():
        d = h.split("->")[1]
        if d.split("_X")[0] not in KINDS or not cs: continue
        oth = {k: v for k, v in byd[d].items() if k != h and k.split("->")[0] != h.split("->")[0]}
        if len(oth) < 2: out[h] = ("fewer than 2 other inputs", len(oth)); continue
        ref = [c for v in oth.values() for c in v]
        bad = [list(c) for c in cs if not any(abs(L(c)[0] - r[0]) <= 4 and abs(L(c)[1] - r[1]) <= 2 for r in ref)]
        out[h] = ("cell outside its mux block", bad) if bad else ("ok", len(oth))
    return out
if __name__ == "__main__":
    if sys.argv[1] == "--entry74":
        r = check(E74); c = collections.Counter(v[0] for v in r.values()); print(c)
        print([(h, v[1]) for h, v in r.items() if v[0] == "cell outside its mux block"][:10])
        print("C4_X39_Y1_N0_I52->R4_X40_Y1_N0_I8:", r.get("C4_X39_Y1_N0_I52->R4_X40_Y1_N0_I8"))
        sys.exit(0)
    e = json.load(gzip.open(sys.argv[1], "rt"))
    codes = {h: v.get("class code") or v.get("own code") or [] for h, v in e["hops"].items()}
    r = check(codes); n = collections.Counter()
    for h, v in e["hops"].items():
        x = r.get(h)
        if x: v["mux-block rule"] = {"result": x[0], "detail": x[1]}
        if v["verdict"] in ("in", "thin") and x and x[0] != "ok":
            v["verdict before the mux rule"] = v["verdict"]; v["verdict"] = "out"; v["reason"] = "mux-block rule: " + x[0]
            n[(h.split("_X")[0] + "->" + h.split("->")[1].split("_X")[0], x[0])] += 1
    e["mux-block rule"] = {"_what": __doc__.split("\n  muxrule")[0], "taken out": {f"{a}: {b}": k for (a, b), k in sorted(n.items())},
                           "in after": sum(v["verdict"] == "in" for v in e["hops"].values()), "thin after": sum(v["verdict"] == "thin" for v in e["hops"].values())}
    json.dump(e, gzip.open(sys.argv[2], "wt"), indent=0)
    print(json.dumps(e["mux-block rule"]["taken out"], indent=1)); print("in", e["mux-block rule"]["in after"], "thin", e["mux-block rule"]["thin after"])
