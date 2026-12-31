#!/usr/bin/env python3
"""m9kport step 5, third version (31 Dec, Tycho item 3): site readiness for 9x512 and 9x1024 with "in" codes only.
 address port k: a line l whose physical-port code (bank, rows, l) is "in" in portpool.json AND a hop wire -> LI_<site>_Il
   with verdict "in" in the input entry v3 (in_entry_v3.json.gz);
 clock: the reader's clock source (m9k-read, per build: BUF / I0 / I1).  BUF counts as ready (no routed switch into the
   block); listed too: whether an "in" route LI -> control input exists (with an "in" hop into that LI);
 output q_a[k]: its buffer (step4b) has an "in" hop in the output entry v3 (out_entry_v3.json.gz) whose target is a LAB local line, or an
   R4/C4 wire with a certified onward switch (table 20dfaa0) into some wire;
 best sites: ready for both layouts, then the most alternatives on the scarcest item;
 gap: per missing item, the thin hops (input entry or output entry) that would supply it with 10 + 10 uses, the uses
   missing per side; greedy: which thin hops make the most site-layouts ready, and the builds that takes (per site, the
   largest number of uses missing over the hops it needs, as all of a site's hops can be forced into one design).
   port5c.py OUT.json"""
import json, gzip, pickle, collections, re, sys
W = "/home/kalle/claude-c10lp-workdir"
PP = json.load(open(W + "/m9kport/portpool.json"))["codes"]
IE = json.load(gzip.open(W + "/m9kh-run/in_entry_v3.json.gz", "rt"))["hops"]
OE = json.load(gzip.open(W + "/m9kh-run/out_entry_v3.json.gz", "rt"))["hops"]
S2 = json.load(open(W + "/m9kport/step2_raw.json"))["codes"]
B4 = json.load(open(W + "/m9kport/step4b.json"))["codes"]
CLK = json.load(open(W + "/m9kport/clock_by_site.json"))
o = pickle.load(open(W + "/m9kread/all2.pkl", "rb"))
sites = sorted({r["site"] for r in o}, key=lambda s: (int(s[1:].split("_Y")[0]), int(s.split("_Y")[1])))
cert_src = set()
for l in gzip.open(W + "/m9k-run/codes/table_20dfaa0.jsonl.gz", "rt"):
    r = json.loads(l)
    if r["bits"] and not r["status"].startswith("not"): cert_src.add(r["pip"].split("->")[0])
phys = {}
for k, v in S2.items():
    ly, p, l = k.split(","); phys[(ly, int(p))] = f"{v['physical port'][0]}{v['physical port'][1]}"
portin = collections.defaultdict(set); portthin = collections.defaultdict(dict)
for k, v in PP.items():
    pr, l = k.rsplit(",", 1)
    if v["verdict"] == "in": portin[pr].add(int(l))
    elif v["verdict"] == "thin": portthin[pr][int(l)] = (max(0, 10 - v["measurement uses"]), max(0, 10 - v["holdout uses"]))
into = collections.defaultdict(lambda: collections.defaultdict(list)); intothin = collections.defaultdict(lambda: collections.defaultdict(list))
ci = collections.defaultdict(set)
for h, e in IE.items():
    a, b = h.split("->")
    m = re.match(r"LOCAL_INTERCONNECT_(X\d+_Y\d+)_N0_I(\d+)$", b)
    if m:
        if e["verdict"] == "in": into[m[1]][int(m[2])].append(h)
        elif e["verdict"] == "thin": u_ = e["uses (measurement, holdout) in these builds"]; intothin[m[1]][int(m[2])].append((h, max(0, 10 - u_[0]), max(0, 10 - u_[1])))
    m = re.match(r"M4K_LEFT_CONTROL_INPUT_(X\d+_Y\d+)_N0_I([01])$", b); ma = re.match(r"LOCAL_INTERCONNECT_(X\d+_Y\d+)_N0_I(\d+)$", a)
    if m and ma and ma[1] == m[1] and e["verdict"] == "in": ci[m[1]].add(int(ma[2]))
qbuf = collections.defaultdict(dict)
for k in B4:
    ly, q, b = k.split(","); qbuf[ly][int(q)] = int(b)
def lab_ok(t): return t.startswith("LOCAL_INTERCONNECT") or t in cert_src
outin = collections.defaultdict(collections.Counter); outthin = collections.defaultdict(list)
for h, e in OE.items():
    m = re.match(r"M4K_BUFFER_(X\d+_Y\d+)_N0_I(\d+)->(.*)$", h)
    if not lab_ok(m[3]): continue
    if e["verdict"] == "in": outin[m[1]][int(m[2])] += 1
    elif e["verdict"] == "thin": outthin[(m[1], int(m[2]))].append((h, max(0, 10 - e["half-A uses"]), max(0, 10 - e["half-B uses"])))
LAY = {"9x512": 9, "9x1024": 10}
tab = {}; cnt = collections.Counter(); score = {}; fixes = collections.defaultdict(list); kinds = collections.Counter()
for s in sites:
    tab[s] = {}; alts = []
    for ly, n in LAY.items():
        miss = []
        for k in range(n):
            pr = phys[(ly, k)]
            ok = [l for l in portin[pr] if into[s][l]]
            alts.append(len(ok))
            if not ok:
                miss.append(f"A{k}"); opts = []
                for l in portin[pr]:                         # port code in, hop into the line thin
                    for h, ma, mb in intothin[s][l]: opts.append(([h], max(ma, mb)))
                for l, (pa, pb) in portthin[pr].items():     # port code thin, hop into the line in or thin
                    if into[s][l]: opts.append(([f"port {pr} line {l}"], max(pa, pb)))
                fixes[(s, ly, f"A{k}")] = opts
        clk = ["BUF"] if CLK.get(s, {}).get("BUF") else []
        if not clk: miss.append("clock")
        cr = sorted(l for l in ci[s] if into[s][l])
        for q in range(int(ly.split("x")[0])):
            b = qbuf[ly][q]; alts.append(outin[s][b])
            if not outin[s][b]:
                miss.append(f"q{q}"); fixes[(s, ly, f"q{q}")] = [([h], max(ma, mb)) for h, ma, mb in outthin[(s, b)]]
        for m_ in miss: kinds[re.sub(r"\d+$", "", m_)] += 1
        tab[s][ly] = {"missing": miss, "clock": clk, "LI -> control input routes with in codes (lines)": cr}
        cnt[(ly, "ready" if not miss else "missing")] += 1
    score[s] = (all(not tab[s][ly]["missing"] for ly in LAY), min(alts), sum(1 for r in o if r["site"] == s))
best = sorted((s for s in sites if score[s][0]), key=lambda s: (-score[s][1], -score[s][2]))[:3]
# gap: per site-layout, can every missing item be fixed by thin hops; uses missing = largest over the cheapest option per item
gap = {}; hopfix = collections.Counter()
for s in sites:
    for ly in LAY:
        miss = tab[s][ly]["missing"]
        if not miss: continue
        need = []; fixable = True
        for m_ in miss:
            opts = fixes.get((s, ly, m_), [])
            if not opts: fixable = False; continue
            best_o = min(opts, key=lambda z: z[1]); need.append((m_, best_o[0][0], best_o[1]))
        gap[f"{s} {ly}"] = {"fixable by thin hops": fixable, "per item (cheapest)": need, "uses missing (max over items)": max((z[2] for z in need), default=None)}
        if fixable:
            for _m, h, _u in need: hopfix[h] += 1
summary = {f"{a}: {b}": n for (a, b), n in sorted(cnt.items())}
fx = [g for g in gap.values() if g["fixable by thin hops"]]
summary["missing items by kind"] = dict(kinds)
summary["site-layouts fixable by thin hops"] = f"{len(fx)} of {len(gap)}"
summary["builds to fix them (sum over site-layouts of max uses missing; one forced design per build)"] = sum(g["uses missing (max over items)"] for g in fx)
print(json.dumps(summary, indent=1))
for s in sites: print(s, {ly: " ".join(v["missing"]) or "ready" for ly, v in tab[s].items()})
print("best:", [(s, score[s][:2]) for s in best]); print("thin hops fixing the most site-layouts:", hopfix.most_common(10))
json.dump({"_what": __doc__, "summary": summary, "sites": tab, "best sites": [{"site": s, "fewest alternatives on any item": score[s][1]} for s in best],
           "gap": gap, "thin hops by site-layouts they fix": hopfix.most_common()}, open(sys.argv[1], "w"), indent=1)
