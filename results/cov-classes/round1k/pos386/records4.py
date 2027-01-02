# records4.py (2 Jan ~18:35, Tycho): RECORDS3h_local.json (hidden-bit verdicts) with the 386 extra positions (pos386-run, key/SEL.json e955fdda):
# per class in SEL, "measured" = the two kept positions + the new one, in place of the bad position it replaces (sel386.py: the filter refuses
# a class with any bad measured position, so adding without replacing changes nothing). The new entry is built as records2/3's entry() does, from
# pos386-run/{A,B}_c.json, {A,B}_local.json, xref_*.json. other_shape is recomputed for every pool PIP of those classes (the positions changed).
# Nothing else changes. Usage (cwd c10lp-us978, C10LP_GOALD=1): records4.py OUT.json
import sys, json, hashlib, collections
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
    m = [e for e in old if e["pip"] in s["kept"]] + [entry(k, C, L, X) for k in s["new"]]
    newm[kk] = m; mk = [skey(e["pip"]) for e in m]
    e = m[-1]; T[("new position", "runs %d" % e["runs"], "flag" if e["flag"] else "no flag", "same bits as kept" if len({q["bits"] for q in m}) == 1 else "bits differ")] += 1
    newm[kk] = (m, mk)
for k, r in REC.items():
    if r["class"] in newm:
        m, mk = newm[r["class"]]; r["measured"] = m; r.pop("other_shape", None)
        sk = skey(k)
        if sk is not None and None not in mk: r["other_shape"] = sk not in mk
        T[("pool PIPs updated", "other_shape", r.get("other_shape", "left out"))] += 1
json.dump(REC, open(OUT, "w"))
print("records", len(REC), "| classes", len(newm), "| sha256", hashlib.sha256(open(OUT, "rb").read()).hexdigest()[:16])
for x, n in sorted(T.items(), key=str): print(x, n)
