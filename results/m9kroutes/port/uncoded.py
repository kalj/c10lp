#!/usr/bin/env python3
"""m9kport: are the unnamed bits left after the port codes (step 4: 26.3 per block) the cells of the build's hops that have
no code yet?  (Tycho, 31 Dec.)  Per measurement build (17,248):
 - uncoded hops at the block: routed hops M4K_BUFFER_<site> -> * and * -> LOCAL_INTERCONNECT_<site> / control input / clock
   buffer of the block, without a code in the set m9k-read subtracted (read1.codes(): table 20dfaa0 bits, output codes,
   step-1 input codes, rule 2);
 - unnamed bits left after the port codes (as port4.py).
Then: unnamed per uncoded hop overall and per layout; the builds with 0 uncoded hops and what is still unnamed there, by
offset; and how many more uses the uncoded hops would need to reach >= 10.   uncoded.py OUT.json"""
import json, pickle, os, re, sys, collections
W = "/home/kalle/claude-c10lp-workdir"
sys.path.insert(0, W + "/m9kread"); os.environ["C10LP_GOALD"] = "1"; _a = sys.argv; sys.argv = ["x"]; import read1; sys.argv = _a
o = pickle.load(open(W + "/m9kread/all2.pkl", "rb")); S = json.load(open(W + "/m9kport/step2_raw.json"))["codes"]
C = read1.codes()
def rec(fn):
    for d, _w in read1.SRC:
        p = os.path.join(d, fn)
        if os.path.exists(p): return json.load(open(p))
rows = []; hopuse = collections.Counter(); hopsite = collections.defaultdict(set)
for r in o:
    d = rec(r["f"]); ly = r["layout"]; s = r["site"]; sub = set(); unc = set()
    for k, v in d["dests"].items():
        m = re.match(r"PORTAADDR\[(\d+)\]", v[1] or "")
        if m and d["paths"].get(k) and d["paths"][k][-1][0].startswith("LOCAL_INTERCONNECT"):
            c = S.get(f"{ly},{m[1]},{d['paths'][k][-1][0].rsplit('_I', 1)[1]}")
            if c: sub |= {tuple(x) for x in c["code"]}
    for p in d["paths"].values():
        ns = [n[0] for n in p]
        for a, b in zip(ns, ns[1:]):
            h = f"{a}->{b}"
            at = a.startswith(f"M4K_BUFFER_{s}_") or re.match(rf"(LOCAL_INTERCONNECT|M4K_LEFT_CONTROL_INPUT|BLK_CLK_BUF)_{s}_", b)
            if at and h not in C: unc.add(h)
    for h in unc: hopuse[h] += 1; hopsite[h].add(ly)
    left = {tuple(c) for c in r["left"]} - sub
    rows.append((ly, s, len(unc), left))
n = len(rows); U = sum(x[2] for x in rows); L = sum(len(x[3]) for x in rows)
by = collections.defaultdict(lambda: [0, 0, 0])
for ly, s, u, left in rows: by[ly][0] += 1; by[ly][1] += u; by[ly][2] += len(left)
per_layout = {ly: {"builds": a[0], "uncoded hops per build": round(a[1] / a[0], 2), "unnamed per build": round(a[2] / a[0], 1),
                   "unnamed per uncoded hop": round(a[2] / a[1], 2) if a[1] else None} for ly, a in sorted(by.items())}
buck = collections.defaultdict(lambda: [0, 0])
for ly, s, u, left in rows: b = min(u, 10); buck[b][0] += 1; buck[b][1] += len(left)
by_unc = {str(b): {"builds": a[0], "unnamed per build": round(a[1] / a[0], 1)} for b, a in sorted(buck.items())}
clean = [x for x in rows if x[2] == 0]; rest = collections.Counter()
for ly, s, u, left in clean:
    for c in left: rest[c] += 1
need = {"uncoded hops": len(hopuse), "with < 10 uses": sum(1 for v in hopuse.values() if v < 10), "with < 3 uses": sum(1 for v in hopuse.values() if v < 3),
        "uses missing to reach 10 (sum)": sum(10 - v for v in hopuse.values() if v < 10)}
summary = {"builds": n, "uncoded hops per build": round(U / n, 2), "unnamed per build": round(L / n, 1), "unnamed per uncoded hop": round(L / U, 2) if U else None,
           "per layout": per_layout, "by number of uncoded hops": by_unc,
           "clean builds (0 uncoded hops)": len(clean), "unnamed per clean build": round(sum(len(x[3]) for x in clean) / len(clean), 2) if clean else None,
           "uncoded hops: uses": need}
print(json.dumps(summary, indent=1))
json.dump({"_what": __doc__, "summary": summary, "clean builds: unnamed by offset": [[list(c), k] for c, k in rest.most_common()],
           "uncoded hops": {h: {"uses": v, "layouts": sorted(hopsite[h])} for h, v in hopuse.most_common()}}, open(sys.argv[1], "w"), indent=0)
