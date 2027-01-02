# records3.py (2 Jan ~15:48, Tycho): records2.py (a2f50fe8) with one change: driver null ONLY where the index has no hop into the source wire;
# 2 or more hops -> the string "ERROR: n hops into the source wire" (not a wire name: the filter refuses it). For reusegate.py 3282fc0.
# Records for mapping/reusegate.py in its 57c227d format (research/84-reuse-rule, sha256 c1dc56194ccce667), from the round of 1,000, tile version
# (analyse_tile.py 080f7355) and v3 (cconf3.py 01da54bf on round1k-run/covt). Replaces records.py (3db07595, 1575c08's format; never run).
# Written 2 Jan ~15:27 (Tycho), before any v3 output of the round is read.
# Usage (cwd c10lp-us978, master 1895d23, C10LP_GOALD=1, C10LP_INDEX set): records2.py OUT.json   -> RECORDS (local only), counts on stdout.
# Per pool PIP (key/POOL_local.json, 15,880):
#   class = its key. gap = gapsplit.py's gap: vanchor(C4's X, R4's Y) frame - vanchor(R4's X, R4's Y) frame (None if either has no anchor).
#   other_shape = its shape key (checks/shape84/shape.py, 525d5f33, Geo on master's out/goald_exists.json, key(..., 'shape')) is not the key of
#     any of its class's measured positions; the field is left out where a key can't be computed (the filter then refuses the PIP).
#   measured: one entry per position of its class (key/SEL.json "positions", or the 5 "reuse_measured" from reuse4-run): pip = the position's
#     PIP name, gap = its gap, bits = digest (sha256, 16 hex) of the answer's bits relative to the tile anchor; runs = 2 if answered in both runs
#     and equal, 1 if in one run only, 0 if unanswered or the runs differ (bits then "runs differ"); flag = a run flagged it and that run's xref
#     doesn't say "refuted" (analyse_tile's "unrefuted flag").
#   own: verdict = v3's (covt/cconf3.json per_pip[pip]["v2"]); "no corpus build" if cconf3 had none; "not checked" if not in the corpus check.
#     builds = per corpus build routing the PIP: {"build": the index's build name, "driver": the source wire's driver in it (None unless exactly
#     one), "on": the target wire's continuations in it}.
#   certified_into: a PIP certified on master 1895d23 (out/strict_switches_goald.json) leads into the target wire.
import sys, json, glob, hashlib, collections
sys.path[:0] = ["mapping", "lib", "flow"]; import numpy as np, classsolve as CS, basegen as B
W = "/home/kalle/claude-c10lp-workdir"; D = W + "/round1k-run"; R4 = W + "/reuse4-run"; OUT = sys.argv[1]
sys.path.insert(0, W + "/rgate-run"); import shape as SH
anc = {(x, y): (f0, l0) for (x, y), f0, l0 in B.labs()}
def anchor(u, v):   # analyse_tile.py's anchor
    pu0, pv0 = CS.parse(u), CS.parse(v)
    if u.startswith("C4_") and v.startswith("R4_") and pu0 and pv0:
        a = CS.vanchor(pu0[1], pv0[2], anc)
        if a: return a
    pv = CS.parse(v); a = CS.vanchor(pv[1], pv[2], anc) if pv else None
    if not a: pu = CS.parse(u); a = CS.vanchor(pu[1], pu[2], anc)
    return a
def gap(k):         # gapsplit.py's gap
    u, v = k.split("->"); pu, pv = CS.parse(u), CS.parse(v)
    if not (pu and pv): return None
    a = CS.vanchor(pu[1], pv[2], anc); b = CS.vanchor(pv[1], pv[2], anc)
    return None if a is None or b is None else int(a[0] - b[0])
GEO = SH.Geo(SH.load("out/goald_exists.json"))
def skey(k):
    try: return json.dumps(GEO.key(SH.pip(k)), default=list)
    except Exception: return None
def digest(k, near):
    a = anchor(*k.split("->")); rel = sorted([f - a[0], w - a[1]] for f, w in near)
    return hashlib.sha256(json.dumps(rel).encode()).hexdigest()[:16]
C, L, X = {"A": {}, "B": {}}, {"A": {}, "B": {}}, {"A": {}, "B": {}}
for r, o in (("A", "B"), ("B", "A")):
    C[r] = json.load(open(D + "/tile/%s_c.json" % r)); L[r] = json.load(open(D + "/tile/%s_local.json" % r))
    for f in sorted(glob.glob(D + "/judged/xref_c*%sin%s.json" % (r, o))): X[r].update(json.load(open(f)))
C4 = {r: json.load(open(R4 + "/%s_c.json" % r)) for r in "AB"}; L4 = {r: json.load(open(R4 + "/%s_local.json" % r)) for r in "AB"}
X4 = {"A": json.load(open(R4 + "/xref_AinB.json")), "B": json.load(open(R4 + "/xref_BinA.json"))}
def entry(k, Cs, Ls, Xs):
    ans = {r: digest(k, Ls[r][k]["near"]) for r in "AB" if Cs[r].get(k, {}).get("status") == "answer"}
    flag = any(Cs[r].get(k, {}).get("status") == "flagged" and Xs[r].get(k, {}).get("verdict") != "refuted" for r in "AB")
    if len(ans) == 2: bits, runs = (ans["A"], 2) if ans["A"] == ans["B"] else ("runs differ", 0)
    elif ans: bits, runs = next(iter(ans.values())), 1
    else: bits, runs = None, 0
    return dict(pip=k, gap=gap(k), bits=bits, runs=runs, flag=flag)
SEL = json.load(open(D + "/key/SEL.json")); P = json.load(open(D + "/key/POOL_local.json"))
meas = {kk: [entry(k, C, L, X) for k in pos] for kk, pos in SEL["positions"].items()}
meas.update({kk: [entry(k, C4, L4, X4) for k in pos] for kk, pos in SEL["reuse_measured"].items()})
mkeys = {kk: [skey(e["pip"]) for e in m] for kk, m in meas.items()}
V3 = json.load(open(D + "/covt/cconf3.json"))["per_pip"]; CHECKED = set(json.load(open(D + "/covt/key/PRED.json")))
into = set(h.split("->")[1] for h in json.load(open("out/strict_switches_goald.json")) if "->" in h)
pips = [k for kk in P["rank"] for k in P["groups"][kk]]; keyof = {k: kk for kk in P["rank"] for k in P["groups"][kk]}
ix = CS.load_raw(CS.INDEX); nodes = ix["nodes"]; names = ix["names"]; nid = {n: i for i, n in enumerate(nodes)}
want = {(int(nid[k.split("->")[0]]) << 32) | int(nid[k.split("->")[1]]): k for k in pips if all(w in nid for w in k.split("->"))}
wk = np.array(sorted(want), dtype=np.int64); ctx = collections.defaultdict(list)
for b, a in enumerate(ix["hops"]):
    if not len(a): continue
    hk = (a[:, 0].astype(np.int64) << 32) | a[:, 1]; m = np.isin(hk, wk)
    if not m.any(): continue
    for h in hk[m].tolist():
        u, v = h >> 32, h & 0xffffffff; dr = a[a[:, 1] == u][:, 0].tolist()
        ctx[want[h]].append({"build": str(names[b]), "driver": nodes[int(dr[0])] if len(dr) == 1 else None if not dr else "ERROR: %d hops into the source wire" % len(dr), "on": sorted(nodes[int(x)] for x in a[a[:, 0] == v][:, 1].tolist())})
REC = {}; T = collections.Counter()
for k in pips:
    kk = keyof[k]; u, v = k.split("->")
    if k in V3: verdict = V3[k]["v2"]
    elif k in CHECKED: verdict = "no corpus build"
    else: verdict = "not checked"
    r = {"class": kk, "gap": gap(k), "measured": meas[kk], "own": {"verdict": verdict, "builds": ctx.get(k, [])}, "certified_into": v in into}
    sk = skey(k)
    if sk is not None and None not in mkeys[kk]: r["other_shape"] = sk not in mkeys[kk]
    REC[k] = r
    T[("own", verdict)] += 1; T[("certified_into", r["certified_into"])] += 1; T[("gap known", r["gap"] is not None)] += 1
    T[("other_shape", r.get("other_shape", "left out"))] += 1; T[("gap in class gaps", r["gap"] in {e["gap"] for e in meas[kk]})] += 1
    T[("positions answered in both runs, equal", sum(e["runs"] >= 2 for e in meas[kk]))] += 1
    T[("builds", min(len(r["own"]["builds"]), 3))] += 1; T[("a build with driver null", any(x["driver"] is None for x in r["own"]["builds"]))] += 1; T[("a build with an ERROR driver", any(isinstance(x["driver"], str) and x["driver"].startswith("ERROR") for x in r["own"]["builds"]))] += 1; T[("a build with no continuation", any(not x["on"] for x in r["own"]["builds"]))] += 1
json.dump(REC, open(OUT, "w"))
print("records", len(REC), "| sha256", hashlib.sha256(open(OUT, "rb").read()).hexdigest()[:16])
for x, n in sorted(T.items(), key=str): print(x, n)
cl = collections.Counter(("class positions runs", tuple(sorted(e["runs"] for e in m)), "flag" if any(e["flag"] for e in m) else "") for m in meas.values())
for x, n in sorted(cl.items(), key=str): print(x, n)
