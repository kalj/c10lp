# Records for mapping/reusegate.py (research/84-reuse-rule 1575c08, ef224d21) from the round of 1,000, tile version (analyse_tile.py 080f7355)
# and v3 (cconf3.py 01da54bf on round1k-run/covt). Written 2 Jan ~15:30 (Tycho), before any v3 output of the round is read.
# Usage (cwd c10lp-us978, master 1895d23, C10LP_GOALD=1, C10LP_INDEX set): records.py OUT.json   -> RECORDS (local only: it holds no bits, but
# the digests and positions stay on benny anyway), plus counts on stdout.
# Per pool PIP (key/POOL_local.json, 15,880):
#   kind "C4>R4" / "R4>C4" / "R4>R4" / other from the wire names; class = its key; src / dst = [x, y] of u / v.
#   measured: one entry per position of its class (key/SEL.json "positions", or the 5 of "reuse_measured" from reuse4-run):
#     bits = digest (sha256, 16 hex) of the answer's bits relative to the tile anchor (analyse_tile's anchor); runs = 2 if answered in both
#     runs and the two answers are equal, 1 if answered in one run only, 0 if unanswered or the two runs differ (then bits = "runs differ");
#     flag = a run flagged it and that run's xref doesn't say "refuted" (analyse_tile's "unrefuted flag").
#   own: verdict = v3's verdict (covt/cconf3.json per_pip[pip]["v2"]); "no corpus build" if cconf3 found none; "not checked" if the PIP
#     wasn't in the corpus check (class not measured). builds = per corpus build routing the PIP (one index hop array = one build, as
#     chain_tile.py): [the source wire's driver in that build (None if not exactly one), [the target wire's continuations in that build]].
#   certified_into: a PIP certified on master 1895d23 (out/strict_switches_goald.json) leads into the target wire.
import sys, json, glob, hashlib, collections
sys.path[:0] = ["mapping", "lib", "flow"]; import numpy as np, classsolve as CS, basegen as B
W = "/home/kalle/claude-c10lp-workdir"; D = W + "/round1k-run"; R4 = W + "/reuse4-run"; OUT = sys.argv[1]
anc = {(x, y): (f0, l0) for (x, y), f0, l0 in B.labs()}
def anchor(u, v):   # analyse_tile.py's anchor, verbatim in effect
    pu0, pv0 = CS.parse(u), CS.parse(v)
    if u.startswith("C4_") and v.startswith("R4_") and pu0 and pv0:
        a = CS.vanchor(pu0[1], pv0[2], anc)
        if a: return a
    pv = CS.parse(v); a = CS.vanchor(pv[1], pv[2], anc) if pv else None
    if not a: pu = CS.parse(u); a = CS.vanchor(pu[1], pu[2], anc)
    return a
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
    return dict(pos=k, bits=bits, runs=runs, flag=flag)
SEL = json.load(open(D + "/key/SEL.json")); P = json.load(open(D + "/key/POOL_local.json"))
meas = {kk: [entry(k, C, L, X) for k in pos] for kk, pos in SEL["positions"].items()}
meas.update({kk: [entry(k, C4, L4, X4) for k in pos] for kk, pos in SEL["reuse_measured"].items()})
V3 = json.load(open(D + "/covt/cconf3.json"))["per_pip"]; CHECKED = set(json.load(open(D + "/covt/key/PRED.json")))
into = set(h.split("->")[1] for h in json.load(open("out/strict_switches_goald.json")) if "->" in h)
pips = [k for kk in P["rank"] for k in P["groups"][kk]]; keyof = {k: kk for kk in P["rank"] for k in P["groups"][kk]}
ix = CS.load_raw(CS.INDEX); nodes = ix["nodes"]; nid = {n: i for i, n in enumerate(nodes)}
want = {(int(nid[k.split("->")[0]]) << 32) | int(nid[k.split("->")[1]]): k for k in pips if all(w in nid for w in k.split("->"))}
wk = np.array(sorted(want), dtype=np.int64); ctx = collections.defaultdict(list)
for a in ix["hops"]:
    if not len(a): continue
    hk = (a[:, 0].astype(np.int64) << 32) | a[:, 1]; m = np.isin(hk, wk)
    if not m.any(): continue
    for h in hk[m].tolist():
        u, v = h >> 32, h & 0xffffffff; dr = a[a[:, 1] == u][:, 0].tolist()
        ctx[want[h]].append([nodes[int(dr[0])] if len(dr) == 1 else None, sorted(nodes[int(x)] for x in a[a[:, 0] == v][:, 1].tolist())])
def kind(u, v):
    t = lambda w: "C4" if w.startswith("C4_") else "R4" if w.startswith("R4_") else w.split("_")[0]
    return t(u) + ">" + t(v)
REC = {}; T = collections.Counter()
for k in pips:
    u, v = k.split("->"); pu, pv = CS.parse(u), CS.parse(v)
    if k in V3: verdict = V3[k]["v2"]
    elif k in CHECKED: verdict = "no corpus build"
    else: verdict = "not checked"
    REC[k] = {"kind": kind(u, v), "class": keyof[k], "src": [pu[1], pu[2]] if pu else None, "dst": [pv[1], pv[2]] if pv else None,
              "measured": meas[keyof[k]], "own": {"verdict": verdict, "builds": ctx.get(k, [])}, "certified_into": v in into}
    T[("kind", REC[k]["kind"])] += 1; T[("own", verdict)] += 1; T[("certified_into", v in into)] += 1
    T[("positions in two runs", sum(e["runs"] >= 2 for e in meas[keyof[k]]))] += 1
json.dump(REC, open(OUT, "w"))
print("records", len(REC), "| sha256", hashlib.sha256(open(OUT, "rb").read()).hexdigest()[:16])
for x, n in sorted(T.items(), key=str): print(x, n)
cl = collections.Counter()
for kk, m in meas.items():
    r = [e["runs"] for e in m]; cl[("class positions runs", tuple(sorted(r)), "flag" if any(e["flag"] for e in m) else "")] += 1
for x, n in sorted(cl.items(), key=str): print(x, n)
