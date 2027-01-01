#!/usr/bin/env python3
"""rk106-run/anal.py OUT.json (in c10lp-rk106): the constant-data-pin builds of ramc.py, read three ways (#106, Tycho 1 Jan 10:00):
  fitter report: RAM summary row (mode, port depths / widths), M9Ks used, total memory bits;
  RCF (rcfroutes.json): what drives each data input atom's PORTADATAIN (a register d[k], ~GND / ~VCC, nothing), from where, how many hops;
  lib/m9kblock.read(ram=True): layout, mode, config-bit problems; and set cells of the block's band (outside the contents array)
  compared between builds.
Comparisons per (size, site, seed): each tied build against its partner (same seed, pin from its register, same contents), and the
0-tied against the 1-tied build of the same pin and contents: a band cell outside the contents array that differs there while the tied
pin's route is the same hop list is configuration that depends on the constant.  Counts and names only; cells stay local."""
import os, sys, re, json, glob, collections
C = "/home/kalle/claude-c10lp-workdir/c10lp-rk106"; os.chdir(C); sys.path[:0] = [C + "/lib"]
import m9kblock as B, m9kpatch
BD = C + "/out/builds/"
OUTF = sys.argv[1]


def fn(design, site, seed):
    return BD + f"c10_016__ramp-{design}-{site}-s{seed}__vidor"


def fit(p):
    t = open(p + ".fit.rpt", errors="replace").read()
    row = re.search(r"^; altsyncram\S*ALTSYNCRAM\s*;([^\n]*)", t, re.M)
    f = [x.strip() for x in row[1].split(";")] if row else []
    m9k = re.search(r"^; M9Ks\s*;\s*(\d+)", t, re.M)
    bits = re.search(r"^; Total memory bits\s*;\s*([\d,]+)", t, re.M)
    return {"rows": len(re.findall(r"^; altsyncram\S*ALTSYNCRAM", t, re.M)), "type": f[0] if f else None, "mode": f[1] if f else None,
            "A": f"{f[4]}x{f[3]}" if f else None, "B": f"{f[6]}x{f[5]}" if f else None,
            "M9Ks": int(m9k[1]) if m9k else None, "memory bits": int(bits[1].replace(",", "")) if bits else None}


def drivers(p):
    """{bit k: (net, first node, last node, hops)} for the data input atoms"""
    out = {}
    for sig, bl in json.load(open(p + ".rcfroutes.json"))["nets"].items():
        for x in bl:
            port = x["dest"][1] or ""
            if port.startswith("PORTADATAIN"):
                md = re.search(r"\|(?:q_[ab]|ram_block\w*?)\[?(\d+)", x["dest"][0] or "")
                k = int(md[1]) if md else None
                out[k] = (sig, x["path"][0] if x["path"] else None, x["path"][-1] if x["path"] else None, len(x["path"]), tuple(x["path"]))
    return out


def band(rb, site):
    x, y = B._site(site); f0 = m9kpatch.F[x]
    return {(f - f0, u) for f in range(f0 + B.FIRST, B.END[x]) for u, (b, pl) in B._positions(y).items() if B.is_set(rb, (f, b, pl))}


def array(site, layout):
    x, y = B._site(site); f0 = m9kpatch.F[x]; pos = B._positions(y)
    back = {(f, b, pl): (f - f0, u) for f in range(f0 + B.FIRST, B.END[x]) for u, (b, pl) in pos.items()}
    w, d = layout
    return {back[m9kpatch.cell(site, a, b, layout)] for a in range(d) for b in range(w)}


def read(design, site, seed):
    p = fn(design, site, seed)
    if not os.path.exists(p + ".rcfroutes.json"):
        return None
    rb = open(p + ".rbf", "rb").read()
    r = B.read(rb, site, ram=True)
    return {"p": p, "rb": rb, "fit": fit(p), "drv": drivers(p), "layout": r["layout"], "mode": r["mode"], "words": r["words"],
            "config problems": sum("config bit" in x for x in r["problems"]), "band": band(rb, site)}


def tied(design):
    return {int(k): v for k, v in re.findall(r"k(\d)c([01])", design)}


res = collections.defaultdict(collections.Counter); notes = collections.defaultdict(list)
fits = collections.Counter(); drv = collections.Counter(); srcs = collections.Counter()
for size in ("9x512", "9x32"):
    for site in ("X13_Y9", "X25_Y10"):
        for seed in (9100, 9101, 9102):
            P = read(f"sdpn{size}", site, seed)
            if P is None:
                res["missing"]["partner"] += 1; continue
            A = array(site, P["layout"])
            fits[("partner", size, json.dumps(P["fit"]))] += 1
            for k in range(9):
                if not P["drv"].get(k) or not P["drv"][k][0].startswith("d["):
                    res["CONTROL FAILED"][f"partner D{k} not routed from its register"] += 1
            for cm in ("n", "f"):
                for k in (0, 2, 3, 8):
                    pair = {}
                    for v in (0, 1):
                        des = f"cst{size}_k{k}c{v}_{cm}"
                        X = read(des, site, seed)
                        ref = P if cm == "n" else read(f"cst{size}_k{k}r{v}_{cm}", site, seed)
                        if X is None or ref is None:
                            res["missing"][des] += 1; continue
                        if cm == "f":
                            if not ref["drv"].get(k) or not ref["drv"][k][0].startswith("d["):
                                res["CONTROL FAILED"][f"forced partner D{k} not routed from its register"] += 1
                            fits[("forced partner", size, json.dumps(ref["fit"]))] += 1
                        pair[v] = X
                        g = f"{size} contents {'random' if cm == 'n' else 'column = constant'}"
                        fits[(f"tied {v}, {g}", size, json.dumps(X["fit"]))] += 1
                        d = X["drv"].get(k)
                        drv[(g, f"tied {v}", d[0] if d else "not routed")] += 1
                        if d:
                            srcs[(f"tied {v}", d[1].rsplit("_N0", 1)[0].split("_X")[0] + " " + ("in the block's row" if f"_Y{site.split('_Y')[1]}_" in d[1] else "other row"), d[3])] += 1
                        res[g]["builds"] += 1
                        res[g]["same layout/mode as partner"] += (X["layout"], X["mode"]) == (ref["layout"], ref["mode"])
                        res[g]["config-bit problems"] += X["config problems"] > 0
                        others = all(X["drv"].get(j) and X["drv"][j][4] == ref["drv"].get(j, (0,) * 5)[4] for j in range(9) if j != k)
                        res[g]["other 8 data routes same as partner"] += others
                        nb = (X["band"] ^ ref["band"]) - A
                        res[g]["band cells (not contents) differing from partner: builds with any"] += bool(nb)
                        res[g]["band cells (not contents) differing from partner: total"] += len(nb)
                        if X["words"] and ref["words"]:
                            colx = [w >> k & 1 for w in X["words"]]; colr = [w >> k & 1 for w in ref["words"]]
                            res[g]["column k read back equal to the partner's"] += colx == colr
                            res[g]["column k all = constant"] += all(c == v for c in colx)
                            res[g]["other columns equal to the partner's"] += all((a & ~(1 << k)) == (b & ~(1 << k)) for a, b in zip(X["words"], ref["words"]))
                    if len(pair) == 2:
                        g = f"{size} contents {'random' if cm == 'n' else 'column = constant'}: tied 0 vs tied 1"
                        a, b = pair[0], pair[1]
                        same_route = a["drv"].get(k) and b["drv"].get(k) and a["drv"][k][4] == b["drv"][k][4]
                        nb = (a["band"] ^ b["band"]) - A
                        res[g]["pairs"] += 1
                        res[g]["tied pin's route the same hop list"] += bool(same_route)
                        res[g]["pairs with band cells (not contents) differing"] += bool(nb)
                        res[g]["pairs with band cells differing while the route is the same"] += bool(nb) and bool(same_route)
                        res[g]["pairs with band cells differing while the route is the same: cells in RAM_NAMED"] += len(nb & B.RAM_NAMED) if same_route else 0
                        res[g]["bytes differing in the whole RBF"] += sum(x != y for x, y in zip(a["rb"], b["rb"]))
                        if nb and same_route:
                            notes["CONSTANT-DEPENDENT CELL CANDIDATES (local only)"].append([size, site, seed, cm, k, sorted(nb)])
            X = read(f"cst{size}_k0c0k8c1_n", site, seed)
            if X:
                g = f"{size} two pins (D0 = 0, D8 = 1), contents random"
                res[g]["builds"] += 1
                res[g]["same layout/mode as partner"] += (X["layout"], X["mode"]) == (P["layout"], P["mode"])
                res[g]["config-bit problems"] += X["config problems"] > 0
                for k in (0, 8):
                    d = X["drv"].get(k); drv[(g, f"D{k}", d[0] if d else "not routed")] += 1
                fits[(g, size, json.dumps(X["fit"]))] += 1
out = {"counts": {k: dict(v) for k, v in res.items()},
       "fitter RAM summary (kind, size, summary): builds": [[k[0], k[1], json.loads(k[2]), n] for k, n in sorted(fits.items())],
       "tied pin's driver net: builds": [[*k, n] for k, n in sorted(drv.items())],
       "tied pin's route source (kind, first node type and row, hops): builds": [[*k, n] for k, n in sorted(srcs.items())]}
json.dump(out, open(OUTF, "w"), indent=1)
json.dump(notes, open(OUTF.replace(".json", "_local_cells.json"), "w"), indent=0)
print(json.dumps(out, indent=1))
print("constant-dependent cell candidates:", len(notes["CONSTANT-DEPENDENT CELL CANDIDATES (local only)"]))
