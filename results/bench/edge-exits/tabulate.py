# one reason per switch (the first thing that blocks it, in certify's order), with the solver's reason for its class key
import json, collections, statistics
d = json.load(open("status.json")); sw = d["switches"]
sv = json.load(open("solvewhy.json")); npj = json.load(open("notpriced.json"))
def solver(r):
    if not r["key"]: return "no class key"
    return sv.get(r["key"], {}).get("why", "?")
SOLV = {"accepted": "class code accepted", "fewer than 3 positions": "fewer than 3 positions (class rule)",
        "fewer than 6 specimens": "fewer than 6 specimens", "no model location": "no model location (switch model has no mux for it)",
        "halves disagree": "several candidate codes (halves disagree)", "empty code": "no candidate code (empty)",
        "contradicted by a corpus use": "class failed a check (contradicted by a corpus use)"}
def reason(r):
    s = r["status"]
    if "held" in s: return "hold"
    if "refused" in s or "d1_excluded" in s: return "refusal (Quartus)"
    if "mux_outliers" in s or "differ" in s: return "failed a check (" + s[5:50] + ")"
    if "edge numbering" in s: return "edge numbering guard"
    if "hole" in s: return "hole rule: class codes don't apply next to the hole"
    if not s.startswith("not"): return "certify passes; not in the strict table"
    if s == "not priced": return "not priced: the switch model has no cells"
    return "not measured; solver: " + SOLV.get(solver(r), solver(r))
rows = {}
for h, r in sw.items():
    rows[h] = dict(area=r["area"], uses=r["uses"], reason=reason(r), solver=SOLV.get(solver(r), solver(r)),
                   model=npj.get(h, "").split(" | ")[0] or None, kind=r["kind"], status=r["status"], key=r["key"],
                   specimens=sv.get(r["key"] or "", {}).get("specimens"), positions=sv.get(r["key"] or "", {}).get("positions"))
json.dump(rows, open("reasons.json", "w"), indent=0)
tables = {}
for a in ("corner", "row Y20", "interior (control)"):
    hs = [h for h in rows if rows[h]["area"] == a]
    c = collections.defaultdict(list)
    for h in hs: c[rows[h]["reason"]].append(rows[h]["uses"])
    print(f"== {a}: {len(hs)} switches")
    tables[a] = []
    for k, us in sorted(c.items(), key=lambda kv: -len(kv[1])):
        print(f"  {len(us):5d} {100*len(us)/len(hs):5.1f}%  median builds {statistics.median(us):6.0f}  {k}")
        tables[a].append({"reason": k, "switches": len(us), "share": round(len(us) / len(hs), 3), "median builds per switch": statistics.median(us)})
    # cross: blocker x solver for the two big blockers
    for blk in ("not priced: the switch model has no cells", "hole rule: class codes don't apply next to the hole"):
        cc = collections.Counter(rows[h]["solver"] for h in hs if rows[h]["reason"] == blk)
        if cc: print(f"     {blk[:30]} x solver:", dict(cc.most_common()))
json.dump(tables, open("tables.json", "w"), indent=1)
