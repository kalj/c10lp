"""analyse_lines.py: per line case (res_lines.jsonl): outcome KEPT (honoured, no 170086 on the WE) / DROPPED (170086 on the WE signal) /
ILLEGAL (170085 cannot route, 170093, 170090 on the WE signal, or RCF error on its block without 170086) / OTHER; fast-corner ic; alone on its
wires in Quartus's final routing (no other path of the net shares a wire of the route after the LE_BUFFER). -> lines_analysed.json"""
import json, re, sys
def paths(rcf, sig):
    i0 = rcf.find(f"signal_name = {sig} {{\n");
    if i0 < 0: return []
    blk = rcf[i0:rcf.index("\n}", i0)]; out = []; cur = []; labels = {}
    for l in blk.split("\n")[1:]:
        l = l.strip()
        if not l: cur = []; continue
        m = re.match(r"branch_point = (\S+);", l)
        if m: cur = list(labels[m[1]]); continue
        m = re.match(r"label = (\S+), (\w+:X\d+Y\d+S0I\d+);", l)
        if m: cur.append(m[2]); labels[m[1]] = list(cur); continue
        m = re.match(r"(\w+:X\d+Y\d+S0I\d+);", l)
        if m: cur.append(m[1]); continue
        if l.startswith("dest") and "PORTAWE" in l: out.append(list(cur))
    return out
rows = []
for l in open("res_lines.jsonl"):
    r = json.loads(l); w = "work/" + r["name"]
    if "error" in r: rows.append(dict(name=r["name"], group=r["group"], route=r["route"], outcome="ERROR " + r["error"][:80])); continue
    s = r["signal"]; fit = open(w + "/fit.out").read()
    msgs = set(re.findall(r"\((1700\d\d)\): [^\n]*?signal \"" + re.escape(s) + '"', fit))
    ps = paths(open(w + "/fuzz.rcf").read(), s) if r.get("fit_rc") == 0 and r.get("ba") != "failed" else []
    hon = r["route"] in ps
    others = [p for p in ps if p != r["route"]]
    shared = sorted({x for p in others for x in p} & set(r["route"][1:]))
    f = (r.get("sta") or {}).get("Fast 1200mV 0C", [None, None])
    out = "KEPT" if hon and "170086" not in msgs else "DROPPED" if "170086" in msgs else "ILLEGAL " + ",".join(sorted(msgs)) if msgs else "rerouted (no message)" if r.get("fit_rc") == 0 else "fit failed"
    rows.append(dict(name=r["name"], group=r["group"], route=r["route"], outcome=out, ic=f[1], slack=f[0], alone=not shared, shared=shared))
json.dump(rows, open("lines_analysed.json", "w"), indent=0)
import collections
print(collections.Counter(r["outcome"].split(" ")[0] for r in rows))
k = [r for r in rows if r["outcome"] == "KEPT"]; d = [r for r in rows if r["outcome"] == "DROPPED"]
print("kept ic min", min((r["ic"] for r in k), default=None), "| dropped: final (replacement) ic min", min((r["ic"] for r in d if r["ic"]), default=None))
print("kept not alone:", sum(1 for r in k if not r["alone"]))
