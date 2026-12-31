#!/usr/bin/env python3
"""M9K output entry, far test pooled over the sites of a class (31 Dec, Tycho).  Output codes repeat by class, so a cell that
belongs to a hop is set at the same RELATIVE position at every site of its class; companions from other placements differ.
Class of an output hop M4K_BUFFER_Xx_Yy_N0_Ii -> K_Xx'_Yy'_N0_Ij: (i, K, x'-x, y'-y, j, x, y mod 4) (the consistency key of
#106).  Relative cell: (frame - F[x], plane-unrolled byte - row origin of y) (m9kpatch.F, m9kblock._origin).
Per tested hop: AND over ALL its uses (measurement + holdout builds), raw bits beyond the baseline, whole frame range, as
relative cells, minus its code.  Per class (>= 3 sites, and for each hop >= 10 uses at the class's other sites): the
surviving cells = intersection over the class's sites; each survivor's rate in builds at the class's sites with that
site's destination undriven (must be 0 to survive).  A survivor that is a cell of a known code of another hop (table
20dfaa0 or the output codes) is a "tied companion" and named; it still puts the hop out.  Classes with fewer sites keep the
first entry's verdict (per-site far cells, listed).
Control: per class, one code cell of the hop is hidden (left in the AND); it must come back as a survivor in every
class tested.
"in" (second entry): own >= 10 measurement + >= 10 holdout uses, sweep pass, all-site dual 0, and no surviving cell (pooled
classes) / no per-site far cell (classes kept).   pooled.py OUT.json.gz"""
import sys, os, json, gzip, glob, collections, re, random
import numpy as np
W = "/home/kalle/claude-c10lp-workdir"; HDR, FB = 32, 255
sys.path.insert(0, W + "/m9kread"); os.environ["C10LP_GOALD"] = "1"; _a = sys.argv; sys.argv = ["x"]; import read1; sys.argv = _a
import m9kpatch
M = read1.M
PL = {7: 0, 6: 251, 5: 502, 4: 753, 3: 1005, 2: 1257, 1: 1509, 0: 1761}
E1 = json.load(gzip.open(W + "/m9kh-run/out_entry.json.gz", "rt"))
HOPS = {h: e for h, e in E1["hops"].items() if e.get("class code")}
HOLD = [(W + "/c10lp-m9kh/out/m9kroutes2h", W + "/c10lp-m9kh/out/tmp/rcf_m9k2h"), (W + "/c10lp-m9kh/out/m9kroutes2ph", W + "/c10lp-m9kh/out/tmp/rcf_m9kph")]
NODE = re.compile(r"(\w+?)_X(\d+)_Y(\d+)_N0_I(\d+)$")
def cls(h):
    a, b = h.split("->"); ma, mb = NODE.match(a), NODE.match(b)
    x, y = int(ma[2]), int(ma[3])
    return (int(ma[4]), mb[1], int(mb[2]) - x, int(mb[3]) - y, int(mb[4]), x, y % 4)
def site(h): m = NODE.match(h.split("->")[0]); return int(m[2]), int(m[3])
BASE = np.frombuffer(open(W + "/c10lp-brepl/out/lo_quartus_0000.rbf", "rb").read(), np.uint8)
os.chdir(W + "/c10lp-m9kread")
builds = []                                     # (rbf path, site "X13_Y10", hops, dsts)
for d_, wk in read1.SRC + HOLD:
    for f in sorted(glob.glob(d_ + "/*.route.json")):
        d = json.load(open(f)); hs, ds = set(), set()
        for p in d["paths"].values():
            ns = [n[0] for n in p]
            for a, b in zip(ns, ns[1:]):
                ds.add(b)
                if f"{a}->{b}" in HOPS: hs.add(f"{a}->{b}")
        builds.append((read1.rbf_of(f, wk, d), d["design"].split(":")[2], hs, ds))
print(len(builds), "builds", flush=True)
uses = collections.defaultdict(list)
for i, b in enumerate(builds):
    for h in b[2]: uses[h].append(i)
acc = {}
for i, b in enumerate(builds):
    if not b[2] or not b[0]: continue
    a = np.frombuffer(open(b[0], "rb").read(), np.uint8) & ~BASE
    for h in b[2]:
        if h in acc: np.bitwise_and(acc[h], a, out=acc[h])
        else: acc[h] = a.copy()
print("ANDs done", flush=True)
nf = (len(BASE) - HDR) // FB
rnd = random.Random(4027); hidden = {}
def relset(h):
    a = acc[h]; x, y = site(h); f0 = m9kpatch.F[x]; o = M._origin(y)
    fb = np.unpackbits(a[HDR:HDR + nf * FB].reshape(nf, FB, 1), axis=2, bitorder="little").astype(bool)
    code = {tuple(c) for c in HOPS[h]["class code"]}
    hid = hidden.get(h)
    return {(int(f) - f0, int(b) + PL[int(p)] - o): (int(f), int(b), int(p)) for f, b, p in zip(*np.nonzero(fb)) if b < 253 and ((int(f), int(b), int(p)) not in code or (int(f), int(b), int(p)) == hid)}
C = collections.defaultdict(list)
for h in acc: C[cls(h)].append(h)
for k, hs in C.items():                                         # control: hide one code cell of the class (same relative cell at every site)
    j = rnd.randrange(2)
    for h in hs: hidden[h] = tuple(HOPS[h]["class code"][j]) if len(HOPS[h]["class code"]) == 2 else None
REL = {h: relset(h) for h in acc}
del acc
own = collections.defaultdict(set)
for l in gzip.open(W + "/m9k-run/codes/table_20dfaa0.jsonl.gz", "rt"):
    r = json.loads(l)
    if r["bits"]:
        for b in r["bits"]: own[tuple(b)].add(r["pip"])
for h, v in json.load(gzip.open(W + "/m9kh-run/m9k_codes_out_own.json.gz", "rt")).items():
    for b in v["cells"]: own[tuple(b)].add(h)
res = {}; ctl = collections.Counter(); surv_by_sites = collections.Counter()
tocount = []                                                    # (class, survivors)
for k, hs in C.items():
    sites = {site(h) for h in hs}
    tot = sum(len(uses[h]) for h in hs)
    ok = len(sites) >= 3 and all(tot - len(uses[h]) >= 10 for h in hs)
    if not ok:
        for h in hs: res[h] = {"pooled": False, "class sites": len(sites)}
        continue
    S = set.intersection(*(set(REL[h]) for h in hs))
    tocount.append((k, hs, S))
# undriven rate of survivors over the class's sites
cnt = {k: collections.Counter() for k, _hs, _S in tocount}; nund = collections.Counter()
bysite = collections.defaultdict(list)
for k, hs, S in tocount:
    for h in hs: bysite["X%d_Y%d" % site(h)].append((k, h, S))
for i, b in enumerate(builds):
    lst = bysite.get(b[1])
    if not lst or not b[0]: continue
    r = None
    for k, h, S in lst:
        if h.split("->")[1] in b[3] or not S:
            if h.split("->")[1] not in b[3]: nund[k] += 1
            continue
        if r is None: r = np.frombuffer(open(b[0], "rb").read(), np.uint8)
        nund[k] += 1
        for rc in S:
            f, bb, p = REL[h][rc]
            if (r[HDR + f * FB + bb] >> p) & 1: cnt[k][rc] += 1
for k, hs, S in tocount:
    surv = sorted(rc for rc in S if cnt[k][rc] == 0)
    hid_rel = None
    h0 = hs[0]
    if hidden.get(h0):
        f, bb, p = hidden[h0]; x, y = site(h0); hid_rel = (f - m9kpatch.F[x], bb + PL[p] - M._origin(y))
    back = hid_rel in surv if hid_rel else None
    ctl["hidden cell back" if back else "hidden cell lost" if back is False else "no hidden cell"] += 1
    real = [rc for rc in surv if rc != hid_rel]
    surv_by_sites[(len({site(h) for h in hs}), "no surviving cell" if not real else "survivors")] += 1
    for h in hs:
        tied = {}
        for rc in real:
            o = own.get(REL[h][rc], set()) - {h}
            if o: tied[str(list(rc))] = sorted(o)[:3]
        res[h] = {"pooled": True, "class sites": len({site(x) for x in hs}), "class uses": sum(len(uses[x]) for x in hs),
                  "undriven builds at the class's sites": nund[k], "surviving cells (relative)": [list(rc) for rc in real],
                  "surviving cells (absolute, this site)": [list(REL[h][rc]) for rc in real], "tied companions": tied}
# second entry
E2 = {"_what": __doc__, "hops": {}}
vc = collections.Counter()
for h, e in E1["hops"].items():
    e = dict(e); p = res.get(h)
    e["far cells (half B, per site)"] = e.pop("far cells (half B)", None)
    if p: e["pooled far test"] = p
    if p and p["pooled"]:
        e["far cells (half B)"] = p["surviving cells (absolute, this site)"]
    else:
        e["far cells (half B)"] = e["far cells (half B, per site)"]
    r = None
    if not e.get("class code"): r = e.get("reason")
    elif e["half-B uses"] < 3: r = "fewer than 3 holdout uses"
    elif e["sweep"] != "pass": r = "sweep flag"
    elif e["dual max k/K"] is None or e["dual max k/K"] > 0: r = "dual (all sites)"
    elif e["far cells (half B)"]: r = "surviving cells (pooled over the class)" if p and p["pooled"] else "far cells (half B, per site; class too small to pool)"
    elif e["half-A uses"] < 10 or e["half-B uses"] < 10: r = "thin"
    e["verdict"] = "in" if r is None else "thin" if r == "thin" else "out"
    e.pop("reason", None)
    if r and r != "thin": e["reason"] = r
    E2["hops"][h] = e; vc[(e["verdict"], e.get("reason", ""))] += 1
E2["counts"] = {f"{a}: {b}" if b else a: n for (a, b), n in sorted(vc.items())}
E2["control"] = dict(ctl); E2["classes by sites"] = {f"{a} sites, {b}": n for (a, b), n in sorted(surv_by_sites.items())}
E2["classes"] = {"pooled": len(tocount), "kept (fewer than 3 sites or 10 other uses)": len(C) - len(tocount)}
print(json.dumps({k: E2[k] for k in ("counts", "control", "classes", "classes by sites")}, indent=1))
json.dump(E2, gzip.open(sys.argv[1], "wt"), indent=0)
