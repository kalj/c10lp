"""#74 gate, item 1 and 3 (Tycho 31 Dec): classes under the amended dual next to the rule as written; K drop per switch;
dual controls under the amended dual; the (e)'s use in ev1-ev4 and the opened switches' classes."""
import json, glob, collections, statistics
W = "/home/kalle/claude-c10lp-workdir"
R = json.load(open("full2/raw.json"))["res"]
used = collections.Counter(); designs = {}
srcs = sorted(glob.glob(W + "/ev[1234]-run/res_*.json"))
for f in srcs:
    for k, e in json.load(open(f)).items():
        if e.get("certified") and e.get("identical") is True:
            for h in set(e.get("routed switches") or []): used[h] += 1
            designs[(f, k)] = 1
def klass(e, p, key):
    bad = e["some clear"] + e["all clear"]; d = e[key]
    if bad or (d is not None and d > 0.01): return "e"
    if used[p]: return "a"
    if d is None or e["uses"] < 3: return "d"
    return "c" if e["uses"] < 10 else "b"
ch = collections.Counter(); rule = collections.Counter(); am = collections.Counter(); drop = []; changed = []
for p, e in R.items():
    if "#" in p: continue
    r, a = klass(e, p, "max k/K"), klass(e, p, "max k/K strict")
    rule[r] += 1; am[a] += 1
    if r != a: ch[f"{r} -> {a}"] += 1; changed.append(p)
    drop.append(max(b["K"] - b["K strict"] for b in e["bits"]))
nz = [x for x in drop if x]
ctl = [(p, e["max k/K"], e["max k/K strict"]) for p, e in R.items() if p.endswith("#dual")]
E = "IO_DATAIN_X3_Y0_N1_I0->C4_X3_Y1_N0_I20"
OP = ["C4_X5_Y0_N0_I35->LOCAL_INTERCONNECT_X6_Y0_N0_I20", "C4_X6_Y0_N0_I34->LOCAL_INTERCONNECT_X6_Y0_N0_I9", "C4_X6_Y0_N0_I36->LOCAL_INTERCONNECT_X6_Y0_N0_I0",
      "C4_X6_Y0_N0_I40->LOCAL_INTERCONNECT_X6_Y0_N0_I1", "IO_DATAIN_X1_Y0_N0_I1->C4_X1_Y1_N0_I37", E, "IO_DATAIN_X3_Y0_N2_I0->C4_X4_Y1_N0_I11",
      "IO_DATAIN_X3_Y0_N2_I1->C4_X4_Y1_N0_I35", "R24_X27_Y5_N0_I0->C4_X35_Y1_N0_I52"]
out = {"classes, rule as written": dict(sorted(rule.items())), "classes, amended dual": dict(sorted(am.items())),
       "class changes (rule -> amended)": dict(ch), "switches that change": changed,
       "K drop per switch (max over code bits of K - K amended)": {"switches with a drop": len(nz), "zero": len(drop) - len(nz),
           "median of nonzero": statistics.median(nz) if nz else 0, "max": max(drop), "> 1,000": sum(x > 1000 for x in drop), "> 10,000": sum(x > 10000 for x in drop)},
       "dual controls, amended": f"{sum(1 for _, a, s in ctl if s is not None and s > 0.01)} of {len(ctl)} failed (k/K {min(s for _, a, s in ctl):.3f}-{max(s for _, a, s in ctl):.3f})",
       "dual controls": [{"seed": p, "k/K rule": a, "k/K amended": s} for p, a, s in ctl],
       "(e) in certified identical ev1-ev4 designs": used[E], "certified identical ev1-ev4 designs": len(designs), "result files": len(srcs),
       "opened 9": {p: {"class rule": klass(R[p], p, "max k/K"), "class amended": klass(R[p], p, "max k/K strict"), "ev1-ev4 designs": used[p], "corpus uses": R[p]["uses"]} for p in OP}}
json.dump(out, open("out/amended.json", "w"), indent=1)
print(json.dumps({k: v for k, v in out.items() if k not in ("dual controls",)}, indent=1))
