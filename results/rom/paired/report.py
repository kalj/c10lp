import json, re, statistics, collections, sys
W = "/home/kalle/claude-c10lp-workdir"; R = W + "/rompair-run"
o = json.load(open(R + "/res_m_old.json")); n = json.load(open(R + "/res_m_new.json"))
ready = [s for s, x in json.load(open(W + "/c10lp-rom2/out/m9k_strict.json"))["sites"].items() if x["ready"]]
def reason(r):
    w = r.get("why", "")
    if r["certified"]: return "certified"
    if "REFUSED" in w: return "refused"
    if "safety timeout" in w or w.strip() == "time-out" or r["seconds"] >= 890: return "timeout"   # a later round hit the 900 s safety timeout; the record keeps only the last lines
    if re.search(r"net \S+ fails", w): return "a net that doesn't route"
    return "other"
keys = sorted(o); assert keys == sorted(n) and len(keys) == 300
cell = collections.Counter(); site = collections.defaultdict(collections.Counter)
for k in keys:
    c = ("both" if o[k]["certified"] and n[k]["certified"] else "only old" if o[k]["certified"] else "only new" if n[k]["certified"] else "neither")
    cell[c] += 1; site[o[k]["site"]][c] += 1
out = {"pairs": dict(cell), "per site": {s: dict(site[s]) for s in sorted(site, key=lambda s: tuple(map(int, re.findall(r"\d+", s))))}}
for nm, d in (("old", o), ("new", n)):
    t = [r["seconds"] for r in d.values()]
    out[nm] = {"certified": sum(r["certified"] for r in d.values()), "identical": sum(r["identical"] is True for r in d.values()),
               "certified but different": sum(r["certified"] and r["identical"] is False for r in d.values()),
               "median s": statistics.median(t), "total s": sum(t),
               "reasons": dict(collections.Counter(reason(r) for r in d.values() if not r["certified"])),
               "sites with no identical design": sorted(set(ready) - {r["site"] for r in d.values() if r["identical"]}),
               "uncertified": {k: [r["site"], reason(r), r["seconds"]] for k, r in sorted(d.items()) if not r["certified"]}}
out["sites with no identical design, either binary"] = sorted(set(ready) - {r["site"] for d in (o, n) for r in d.values() if r["identical"]})
json.dump(out, open(R + "/paired.json", "w"), indent=1)
print(json.dumps({k: v for k, v in out.items() if k != "per site"} | {"old": {k: v for k, v in out["old"].items() if k != "uncertified"}, "new": {k: v for k, v in out["new"].items() if k != "uncertified"}}, indent=1))
for s, c in out["per site"].items():
    if c.get("both", 0) != sum(c.values()): print(s, c)
