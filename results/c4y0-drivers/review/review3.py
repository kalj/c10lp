#!/usr/bin/env python3
"""c4y0-drivers review item 3 (31 Dec, Kepler #74 comment 8237927009; findings checks/74 a3f608e
checks/far74/findings/c4y0_drivers_20261230.json).
(a) For every hop whose class code holds a cell that an UNCERTIFIED table PIP P into another destination claims (Kepler's
    279 'leave out until tested' + 21 own-code passers), and for each such P: P's corpus uses (all 161,911 builds), those
    where the hop's destination d is undriven, and the cell's state there.  A use of P with d undriven and the cell CLEAR
    contradicts the model code of P at that cell; set in all of them supports P's claim.
(b) For the hops whose class code shares a cell with an 'in' local-line candidate d -> LI (c4chk3.py): builds where the
    driver hop is used without the LI hop, and the LI hop without the driver hop, and the cell's state in each.
   review3.py OUT.json [workers]"""
import json, os, sys, gzip, pickle, collections, subprocess
from multiprocessing import Pool
W = "/home/kalle/claude-c10lp-workdir"; CORPUS = W + "/c10lp/out/fuzz_corpus"; HDR, FB = 32, 255
K = json.loads(subprocess.run(["git", "-C", W + "/c10lp", "show", "origin/checks/74:checks/far74/findings/c4y0_drivers_20261230.json"],
                              capture_output=True, text=True, check=True).stdout)
UNC = {}
for sec in ("leave out until tested: an uncertified table PIP into another destination has a cell",
            "own-code passers outside 'in' (X12, X29 ...): an uncertified table PIP into another destination has a cell"):
    for h, L in K[sec].items():
        for cell, p in L: UNC.setdefault(h, []).append((tuple(cell), p, sec.split(":")[0]))
T = json.load(open(W + "/c4drv/chk3/corpus_check.json"))["tests"]
LIC = {h: [(tuple(c), li) for c, li in v["claimed by a local-line candidate"]] for h, v in T.items() if ":" not in h and v.get("claimed by a local-line candidate")}
WANT = {p for L in UNC.values() for _c, p, _s in L} | {li for L in LIC.values() for _c, li in L} | set(LIC)
WANTD = {h.split("->")[1] for h in UNC} | {h.split("->")[1] for h in LIC}

def scan(nm):
    try: d = json.load(open(os.path.join(CORPUS, nm + ".route.json")))
    except Exception: return None
    hops, dst = set(), set()
    for p in (d.get("paths") or {}).values():
        ns = [n[0] for n in p if isinstance(n, list) and n and isinstance(n[0], str)]
        for a, b in zip(ns, ns[1:]):
            if f"{a}->{b}" in WANT: hops.add(f"{a}->{b}")
            if b in WANTD: dst.add(b)
    return nm, hops, dst

def bits(args):
    nm, cells = args
    with open(os.path.join(CORPUS, nm + ".rbf"), "rb") as f: r = f.read()
    return nm, {c: (r[HDR + c[0] * FB + c[1]] >> c[2]) & 1 for c in cells}

if __name__ == "__main__":
    NW = int(sys.argv[2]) if len(sys.argv) > 2 else 10
    names = sorted(f[:-len(".route.json")] for f in os.listdir(CORPUS) if f.endswith(".route.json"))
    uses = collections.defaultdict(list); drv = {}
    with Pool(NW) as pool:
        for r in pool.imap_unordered(scan, names, chunksize=200):
            if not r: continue
            nm, hops, dst = r; drv[nm] = dst
            for h in hops: uses[h].append(nm)
    print("scanned", len(drv), flush=True)
    need = collections.defaultdict(set); plan = []
    for h, L in UNC.items():
        d = h.split("->")[1]
        for c, p, s in L:
            for nm in uses[p]:
                if d not in drv[nm]: need[nm].add(c)
    for h, L in LIC.items():
        for c, li in L:
            for nm in set(uses[h]) ^ set(uses[li]): need[nm].add(c)
    st = {}
    with Pool(NW) as pool:
        for nm, v in pool.imap_unordered(bits, [(nm, sorted(c)) for nm, c in need.items()], chunksize=50): st[nm] = v
    A = {}
    per_pip = collections.defaultdict(dict)
    for h, L in UNC.items():
        d = h.split("->")[1]; e = []
        for c, p, s in L:
            u = uses[p]; ud = [nm for nm in u if d not in drv[nm]]; on = sum(st[nm][c] for nm in ud)
            v = {"cell": list(c), "uncertified PIP": p, "PIP uses": len(u), "uses with d undriven": len(ud), "cell set": on, "cell clear": len(ud) - on,
                 "verdict": "no evidence (no use with d undriven)" if not ud else "P's model code contradicted at this cell" if on < len(ud) else "P's claim supported (set in every use with d undriven)"}
            e.append(v); per_pip[p][f"{list(c)} (hop {h})"] = {k: v[k] for k in ("PIP uses", "uses with d undriven", "cell set", "cell clear", "verdict")}
        A[h] = {"section": L[0][2], "claims": e}
    B_ = {}
    for h, L in LIC.items():
        e = []
        for c, li in L:
            only_h = [nm for nm in uses[h] if nm not in set(uses[li])]; only_li = [nm for nm in uses[li] if nm not in set(uses[h])]
            e.append({"cell": list(c), "local-line candidate": li, "driver uses": len(uses[h]), "LI hop uses": len(uses[li]),
                      "driver without LI hop": len(only_h), "cell set there": sum(st[nm][c] for nm in only_h),
                      "LI hop without this driver": len(only_li), "cell set there ": sum(st[nm][c] for nm in only_li)})
        B_[h] = {"verdict (from chk3)": T[h]["sweep"], "claims": e}
    vc = collections.Counter(v["verdict"] for x in A.values() for v in x["claims"])
    pc = collections.Counter()
    for p, d in per_pip.items():
        vs = {v["verdict"] for v in d.values()}
        pc["contradicted" if any(v.startswith("P's model") for v in vs) else "supported" if any(v.startswith("P's claim") for v in vs) else "no evidence"] += 1
    sep = collections.Counter()
    for x in B_.values():
        for c in x["claims"]:
            sep[("driver without LI hop: " + ("none" if not c["driver without LI hop"] else "cell always set" if c["cell set there"] == c["driver without LI hop"] else "cell sometimes clear")),
                ("LI hop without driver: " + ("none" if not c["LI hop without this driver"] else "cell always set" if c["cell set there "] == c["LI hop without this driver"] else "cell sometimes clear"))] += 1
    summary = {"(a) hops": len(A), "(a) claims (hop, cell, PIP)": dict(vc), "(a) uncertified PIPs": dict(pc),
               "(b) hops sharing a cell with an 'in' local-line candidate": len(B_), "(b) claims": {f"{a} | {b}": n for (a, b), n in sep.items()}}
    print(json.dumps(summary, indent=1))
    json.dump({"_what": __doc__, "summary": summary, "(a) per hop": A, "(a) per uncertified PIP": per_pip, "(b) per hop": B_}, open(sys.argv[1], "w"), indent=1)
