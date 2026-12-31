#!/usr/bin/env python3
"""edge-c4 entry_candidates (31 Dec), for the drivers into / taps out of C4 wires starting in rows EDGE_ROWS (codes
c4gen.py on half A, checks edgechk3.py / farBe.py / review3e.py on half B).  Edge additions: the hop must itself be in
the routed list (c10lp-m9kh out/exists_hops.json.gz "routed"), not only covered by a key; an uncertified PIP claim the
corpus SUPPORTS puts the hop out (contradicted claims: held, as for row 0).
(c4y0-drivers entry3.py) c4y0-drivers entry_candidates v3 (31 Dec), after Kepler's review (#74 comment 8237927009): entry.py plus
 - class code after ownership again (c4chk3.py): a class code that held a cell of a certified PIP into another
   destination is out (Kepler: leave out);
 - a class-code cell in the code of an 'in' local-line candidate of another hop: out;
 - a class-code cell claimed by an uncertified table PIP (Kepler's 279 + 21): out, reason "held: uncertified PIP claim";
   review/item3.json gives per claim whether the corpus contradicts the PIP's model (it does for all 493 with evidence)
   - the hops can come in once the model correction is agreed;
 - far cells from the half-B full-range search (farB.py, up to 1000 uses) as well as half A: out; near misses (1-3 of 300
   undriven builds) are listed, not used for the verdict;
 - Quartus ever refused (d1_excluded / hopfix "refused"): out;
 - "in" needs >= 10 half-B uses; 3-9 is "thin".    entry3.py OUT.json.gz"""
import json, gzip, glob, collections, sys, subprocess
import os
W = "/home/kalle/claude-c10lp-workdir"; D = W + "/edgec4"; TAG = os.environ.get("EDGE_TAG", "r15_20")
ROUTED = set(json.load(gzip.open(W + "/c10lp-m9kh/out/exists_hops.json.gz", "rt"))["routed"])
codes = {}
for f in glob.glob(D + f"/codes/codes_{TAG}_X*.json"): codes.update(json.load(open(f)))
T = json.load(open(D + f"/chk3_{TAG}/corpus_check.json"))["tests"]
_pre = D + f"/chk_{TAG}/corpus_check.json"
EMPTIED = {h for h in json.load(open(_pre))["tests"] if ":" not in h and h not in T} if os.path.exists(_pre) else set()   # rows run only with edgechk3: see its summary groups
MODEL = {}
for _l in gzip.open(W + "/m9k-run/codes/table_20dfaa0.jsonl.gz", "rt"):
    _r = json.loads(_l)
    if _r["bits"]: MODEL[_r["pip"]] = (sorted(map(tuple, _r["bits"])), _r["status"])   # tested before, class code emptied by ownership in chk3
FB = json.load(open(D + f"/farB_{TAG}.json"))["hops"]
I3 = json.load(open(D + f"/unc_{TAG}.json"))["(a) per hop"]
X = W + "/c10lp-brepl/out/"
REF = set(json.load(open(X + "d1_excluded.json"))["excluded"]) | {k for k, v in json.load(open(X + "hopfix.json")).items() if isinstance(v, dict) and v.get("refused")}
out, why = {}, collections.Counter()
for h in sorted(codes):
    v = codes[h]; t = T.get(h); fb = FB.get(h, {})
    e = {"half-A uses": v["uses"], "own code": v["cells"], "far cells (half A)": v["far cells"],
         "far cells (half B)": fb.get("far cells"), "near misses (half B, <= 1% of undriven)": fb.get("near misses (<= 1%)"), "half-B far uses": fb.get("half-B uses")}
    if t:
        e.update({"class code": t["cells"], "class sites": t.get("class sites"), "group": t["group"], "half-B uses": t["uses"],
                  "uses with all cells set": t["uses all cells set"], "sweep": t["sweep"], "dual max k/K": t["dual max k/K"], "K": t["K"], "dual bucket": t["dual bucket"],
                  "removed after class (owned elsewhere)": t.get("removed after class (owned elsewhere)"), "claimed by a local-line candidate": t.get("claimed by a local-line candidate")})
        o = T.get("OWN:" + h) or (t if t["group"] == "class code = own code" else None)
        if o: e["own code on half B"] = {"sweep": o["sweep"], "dual bucket": o["dual bucket"], "uses all cells set": o["uses all cells set"], "same as class code": o is t}
    if h in I3: e["uncertified PIP claims"] = I3[h]["claims"]
    g = t["group"] if t else None
    e["in the routed list"] = h in ROUTED
    mo = MODEL.get(h)
    e["model code"] = {"cells": mo[0], "status": mo[1]} if mo else None
    e["vs model"] = "none" if not mo else "equal" if t and sorted(map(tuple, t["cells"])) == mo[0] else "differs" if t else "no class code"
    sup = [c for c in I3.get(h, {}).get("claims", []) if c["verdict"].startswith("P's claim supported")]
    if h in REF: r = "Quartus refused this hop"
    elif h not in ROUTED: r = "not in the routed list itself"
    elif v["uses"] < 10: r = "fewer than 10 half-A uses (code not tested)"
    elif v["far cells"]: r = "far cells (half A)"
    elif h in EMPTIED or (t and t.get("removed after class (owned elsewhere)")): r = "class code held a cell a certified PIP into another destination owns"
    elif not t: r = "no class code (two sites, neither code a subset of the other)" if v["cells"] else "no class code (own code empty, its class seen nowhere else)"
    elif t.get("claimed by a local-line candidate"): r = "a class-code cell is in the code of an 'in' local-line candidate"
    elif sup: r = "an uncertified PIP's claim on a class-code cell is supported by the corpus"
    elif h in I3: r = "held: an uncertified table PIP claims a class-code cell (see uncertified PIP claims)"
    elif t["uses"] < 3: r = "fewer than 3 half-B uses"
    elif t["sweep"] != "pass": r = "sweep flag"
    elif t["dual max k/K"] is None or t["dual max k/K"] > 0: r = "dual: a code cell set where the destination is undriven"
    elif fb.get("far cells"): r = "far cells (half B)"
    elif t["uses"] < 10: r = "thin"
    else: r = None
    e["verdict"] = "in" if r is None else "thin" if r == "thin" else "out"
    if r and r != "thin": e["reason"] = r
    out[h] = e; why[(h.split("_X")[0] + "->" + h.split("->")[1].split("_X")[0], r or "in")] += 1
cnt = {f"{k[0]}: {k[1]}": n for k, n in sorted(why.items())}
nm = sum(1 for e in out.values() if e["verdict"] == "in" and e.get("near misses (half B, <= 1% of undriven)"))
vm = collections.Counter((e["verdict"], e["vs model"]) for e in out.values()); print("vs model:", dict(vm))
json.dump({"_what": __doc__, "counts": cnt, "'in' hops with half-B near misses": nm, "vs model (verdict, comparison)": {f"{a} / {b}": n for (a, b), n in sorted(vm.items())}, "hops": out}, gzip.open(sys.argv[1], "wt"), indent=0)
for k, n in sorted(why.items()): print(n, k)
print("in with near misses:", nm, "| in:", sum(e["verdict"] == "in" for e in out.values()), "| thin:", sum(e["verdict"] == "thin" for e in out.values()))
