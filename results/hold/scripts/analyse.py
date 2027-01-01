"""analyse.py RES.jsonl: per case, from the work dir: the full WE path in the fresh back-annotation (branch points followed), RCF error
lines mapped to their signals in the written RCF, 170086 warnings for the WE signal, fast-corner ic/slack."""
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
def sig_at(rcf_lines, n):
    for k in range(n - 1, -1, -1):
        m = re.match(r"signal_name = (\S+) \{", rcf_lines[k])
        if m: return m[1]
rows = []
for l in open(sys.argv[1]):
    r = json.loads(l); w = "work/" + r["name"]; s = r["signal"]
    fit = open(w + "/fit.out").read(); wl = open(w + "/fuzz.rcf.written").read().split("\n")
    errs = [sig_at(wl, int(n)) for n in re.findall(r"Error on line number (\d+) in Routing Constraints File", fit)]
    hw = [m for m in re.findall(r'170086\): Routing constraint for signal "([^"]+)"', fit)]
    got = paths(open(w + "/fuzz.rcf").read(), s)
    f = r["sta"].get("Fast 1200mV 0C", [None, None])
    rows.append(dict(name=r["name"], group=r["group"], honoured=r["route"] in got, we170086=hw.count(s), other170086=len(hw) - hw.count(s),
        rcferr_we=errs.count(s), rcferr_other=sorted(set(e for e in errs if e != s)), slack=f[0], ic=f[1], route=r["route"], got=got))
for x in rows:
    print(f"{x['name']:22s} {'KEPT' if x['honoured'] else 'not kept':8s} 170086 WE {x['we170086']} other {x['other170086']} | rcf err WE {x['rcferr_we']} other {x['rcferr_other']} | fast ic {x['ic']} slack {x['slack']}")
    if not x["honoured"]: print("      got", [" -> ".join(g) for g in x["got"]][:2])
json.dump(rows, open(sys.argv[1].replace(".jsonl", "_analysed.json"), "w"), indent=1)
