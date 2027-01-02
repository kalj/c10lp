# records5.py (2 Jan ~18:45, Tycho, for reusegate 36d422f / ec8890f0): records4.py (7274fd7c's version) with two changes. (1) No position is replaced:
# per class in pos386-run/key/SEL.json, "measured" = ALL its positions, the 3 earlier ones (kept + the replaced one) and the new one. (2) other_shape is
# computed, for EVERY pool PIP, against the measured positions that pass the filter's place test only (reusegate.misplaced / held lists at 36d422f).
# For the 386 classes these are the kept two + the new one, as in records4.py. Usage (cwd c10lp-us978, C10LP_GOALD=1): records5.py OUT.json
import sys, json, hashlib, collections, importlib.util
W = "/home/kalle/claude-c10lp-workdir"; OUT = sys.argv[1]
src = open(W + "/rgate-run/records3.py").read().split("C, L, X = ")[0]; exec(src)   # imports, anchor, gap, GEO, skey, digest (no data read)
P3 = W + "/pos386-run"; OUT = sys.argv[1]
def entry(k, Cs, Ls, Xs):   # records3.py's entry(), unchanged
    ans = {r: digest(k, Ls[r][k]["near"]) for r in "AB" if Cs[r].get(k, {}).get("status") == "answer"}
    flag = any(Cs[r].get(k, {}).get("status") == "flagged" and Xs[r].get(k, {}).get("verdict") != "refuted" for r in "AB")
    if len(ans) == 2: bits, runs = (ans["A"], 2) if ans["A"] == ans["B"] else ("runs differ", 0)
    elif ans: bits, runs = next(iter(ans.values())), 1
    else: bits, runs = None, 0
    return dict(pip=k, gap=gap(k), bits=bits, runs=runs, flag=flag)
C = {r: json.load(open(P3 + "/%s_c.json" % r)) for r in "AB"}; L = {r: json.load(open(P3 + "/%s_local.json" % r)) for r in "AB"}
X = {"A": json.load(open(P3 + "/xref_AinB.json")), "B": json.load(open(P3 + "/xref_BinA.json"))}
SEL = json.load(open(P3 + "/key/SEL.json")); REC = json.load(open(W + "/rgate-run/RECORDS3h_local.json"))
T = collections.Counter(); newm = {}
for kk, s in SEL.items():
    old = next(r["measured"] for r in REC.values() if r["class"] == kk)
    assert {e["pip"] for e in old} == set(s["kept"]) | set(s["replaces"]), kk
    m = list(old) + [entry(k, C, L, X) for k in s["new"]]
    e = m[-1]; T[("new position", "runs %d" % e["runs"], "flag" if e["flag"] else "no flag", "same bits as kept" if len({q["bits"] for q in m}) == 1 else "bits differ")] += 1
    newm[kk] = m
spec = importlib.util.spec_from_file_location("reusegate", W + "/c10lp-rgate/mapping/reusegate.py"); G = importlib.util.module_from_spec(spec); spec.loader.exec_module(G)
HELD = G.held_lists(); good = lambda q: not (G.misplaced(q["pip"]) or q["pip"] in HELD[0] or set(q["pip"].split("->")) & HELD[1])
mkc = {}
for k, r in REC.items():
    if r["class"] in newm: r["measured"] = newm[r["class"]]
    was = r.pop("other_shape", None)
    if r["class"] not in mkc: mkc[r["class"]] = [skey(q["pip"]) for q in r["measured"] if good(q)]
    mk = mkc[r["class"]]; sk = skey(k)
    if sk is not None and mk and None not in mk: r["other_shape"] = sk not in mk
    T[("386 class" if r["class"] in newm else "other class", "other_shape", r.get("other_shape", "left out"), "changed" if r.get("other_shape") != was else "same")] += 1
json.dump(REC, open(OUT, "w"))
print("records", len(REC), "| classes", len(newm), "| sha256", hashlib.sha256(open(OUT, "rb").read()).hexdigest()[:16])
for x, n in sorted(T.items(), key=str): print(x, n)
