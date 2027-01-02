# Per-PIP records of the R4->C4 reuse test for the results branch (Tycho 2 Jan ~15:25), in reuse-c4r4's records.json format plus "runs" and v3.
# Names, groups, runs and verdicts only, no bits. Usage (cwd c10lp-us978, C10LP_INDEX set): records.py OUT.json
import sys, json, collections
sys.path[:0] = ["mapping", "lib", "flow"]; import numpy as np, classsolve as CS
R = "/home/kalle/claude-c10lp-workdir/reuse-r4c4-run"; SEL = json.load(open(R + "/key/SEL.json")); CMP = json.load(open(R + "/compare.json"))
CA, CB = json.load(open(R + "/A_c.json")), json.load(open(R + "/B_c.json"))
V2 = json.load(open(R + "/ccin/cconf2.json"))["per_pip"]; V3 = json.load(open(R + "/ccin/cconf3.json"))["per_pip"]
rows = []
for g in SEL:
    if not isinstance(SEL[g], dict): continue
    for kk, e in SEL[g].items():
        for role in ("learn", "test"):
            for t in e[role]: rows.append((t, kk, g + (" forced wrong" if e.get("forced_wrong") == t else ""), "learning" if role == "learn" else "test"))
ix = CS.load_raw(CS.INDEX); nodes = ix["nodes"]; nid = {n: i for i, n in enumerate(nodes)}
want = {(int(nid[t.split("->")[0]]) << 32) | int(nid[t.split("->")[1]]): t for t, *_ in rows if all(w in nid for w in t.split("->"))}
wk = np.array(sorted(want), dtype=np.int64); nb = collections.Counter()
for a in ix["hops"]:
    if not len(a): continue
    hk = (a[:, 0].astype(np.int64) << 32) | a[:, 1]
    for h in set(hk[np.isin(hk, wk)].tolist()): nb[want[h]] += 1
out = []
for t, kk, g, role in rows:
    st = {r: C[t]["status"] for r, C in (("A", CA), ("B", CB))}; ans = [r for r in "AB" if st[r] == "answer"]
    runs = "+".join(ans) if ans else "none"
    if role == "test": outcome = CMP[t]["verdict"]
    else: outcome = "answered in both runs" if len(ans) == 2 else "answered in one run" if ans else "flagged" if "flagged" in st.values() else "not answered"
    out.append(dict(pip=t, key=kk, group=g, role=role, runs=runs, flagged_in=[r for r in "AB" if st[r] == "flagged"], outcome=outcome,
                    v3=V3.get(t, {}).get("v2"), v2=V2.get(t, {}).get("v2"), box=V3.get(t, {}).get("kind"), corpus_builds=nb.get(t, 0) if t in nid or True else None))
json.dump(out, open(sys.argv[1], "w"), indent=0)
print(len(out), collections.Counter((r["role"], r["outcome"]) for r in out), collections.Counter(str(r["v3"]) for r in out))
