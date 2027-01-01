#!/usr/bin/env python3
# (_w36b: the _w36 copy + the rampw3 top-up builds, routes wC measure / wD held out; paths -> rw106-run/chain/o36b)
# (_w36c: the _w36b copy + the rampw4 X13 top-up builds (Tycho 1 Jan ~13:30), routes wE measure / wF held out; paths -> rw106-run/chain/o36c)
# (_w36d: + the rampw5 builds at X13 Y13/Y17, routes wG / wH; paths -> rw106-run/chain/o36d)
# (_w36e: = _w36d paths, wG / wH now also hold rampw6 (seeds 20300-20499); -> rw106-run/chain/o36e)
# (_w36f: wG / wH now also hold rampw7 (X13 Y9/Y13/Y17, seeds 20500-20699); -> rw106-run/chain/o36f)
# (_w36: ram-wide part 2, 1 Jan: the w6 copy with all read data M4K_BUFFER I0..I35, since the 36x256 builds use them all; paths -> rw106-run/chain/o36)
# (_w6: ram-wide part 2, 1 Jan: a copy with the 2,400 36x256 rampw builds added, routes wA measure / wB held out; nothing else changed)
"""ram106-run/rampool_out.py (1 Jan): rampool3.py for MODE out on the RAM out entry: args out OUT.json.gz OUTENTRY.json.gz RAMCODES_IN.json;
class key = the ROM's (with y mod 4; rampool_out4); the RAM output codes join the claims.
RAM inputs (#106, Tycho 31 Dec), a copy of m9kh-run/pool3.py (MODE in): builds = the ramp:sdpold builds (even seeds measure, odd test);
codes from raminhold.py; a class pools over the rows of a block column (key without y mod 4); the RAM codes join the claims.
(original:) M9K entry, pooled far test v3 (31 Dec): v2 plus (a) the n-1 rule as >= max(2, n - 1) sites (v2's "at least 3"
made a cell missing at one site of a 3-site class impossible to find: the all-but-one control was lost there); controls
recorded per class size; (b) the third-cell test (Tycho): from the MEASUREMENT builds alone, per class a cell in the AND
of the hop's measurement uses at >= max(2, n - 1) sites and set in 0 measurement builds with the destination driven by
another source (>= 1 such build) belongs to the hop, not the destination: the hop is out as a 2-cell code and listed
under "third cell" with a holdout retest (all >= 3 holdout uses have the cell; 0 in holdout builds with the destination
undriven or driven by another source).
(v2 header:) M9K entry, pooled far test v2 (31 Dec; Tycho after Kepler's check #106 8239712615), for outputs (MODE=out) and inputs
(MODE=in).   pool2.py MODE OUT.json.gz
Hops: out = output hops with a class code (out_entry.json.gz); in = input hops whose 1-2 cell code passed the holdout
(m9kport/inhold.json).  Builds: measurement + m9k-holdout (25,872).  Relative cell = (frame - F[x], unrolled - row origin)
of the block's site (outputs: the source buffer's site; inputs: the destination's site).
1. Always-set scan: per hop the AND of all its uses (raw bits beyond the baseline, whole frame range), minus its code.
   Per class (>= 3 sites, >= 10 uses outside each hop's site): a candidate cell is in the AND at >= max(2, n - 1) of the n
   sites (v1 needed all n).  Each candidate is listed with its rate in builds at the class's sites with the destination
   undriven, and its rate in builds with the destination driven by ANOTHER source.  A survivor = undriven rate 0.
   Reading of a survivor: set whenever the destination is driven, whoever drives it -> "follows the destination
   (companion)"; 0 with another source -> "follows this hop (a third code cell?)"; no such build -> "unknown".
   Survivors that are cells of another hop's measured code are named (tied companions).  Any survivor puts the hop out.
2. Controls (classes whose code is equal at all sites, 2-cell): cell j left in the AND at all sites -> must come back;
   the other cell left in at all sites but one -> must come back by the n - 1 rule.
3. Claims: a code cell that is also in the measured code of a hop into a DIFFERENT destination (all measured codes:
   table 20dfaa0 any status, output codes, input step-1/contrast codes).  Test per claimant: its uses (in these builds)
   with this hop's destination undriven; cell clear in all (>= 1) = contradicted; set in any = supported -> out;
   no such use = no evidence -> held (out until tested).
4. Classes whose codes differ between sites -> out (the controls do not hold there).
Verdict "in": the first entry's conditions (outputs: >= 3 holdout uses, sweep, all-site dual 0; inputs: holdout sweep +
dual 0) and no survivor, no supported or untested claim, class pooled with equal codes, and >= 10 + 10 uses (else thin)."""
import sys, os, json, gzip, glob, collections, re, random
import numpy as np
W = "/home/kalle/claude-c10lp-workdir"; HDR, FB = 32, 255
sys.path.insert(0, W + "/m9kread"); os.environ["C10LP_GOALD"] = "1"; _a = sys.argv; sys.argv = ["x"]; import read1; sys.argv = _a
import m9kpatch
M = read1.M; MODE = _a[1]; OUTF = _a[2]
PL = {7: 0, 6: 251, 5: 502, 4: 753, 3: 1005, 2: 1257, 1: 1509, 0: 1761}
NODE = re.compile(r"(\w+?)_X(\d+)_Y(\d+)_N0_I(\d+)$")
if MODE == "out":
    E1 = json.load(gzip.open(_a[3], "rt"))["hops"]   # ramout: the RAM out entry (ramoutentry.py)
    HOPS = {h: [tuple(c) for c in e["class code"]] for h, e in E1.items() if e.get("class code")}
    def cls(h):
        a, b = h.split("->"); ma, mb = NODE.match(a), NODE.match(b); x, y = int(ma[2]), int(ma[3])
        return (int(ma[4]), mb[1], int(mb[2]) - x, int(mb[3]) - y, int(mb[4]), x, y % 4)   # ramout4: the ROM's own key (Tycho 1 Jan: R4 track fixed per y mod 4)
    def site(h): m = NODE.match(h.split("->")[0]); return int(m[2]), int(m[3])
else:
    IN = json.load(open(_a[3]))["codes"]
    E1 = {h: v for h, v in IN.items() if v["passed"]}
    HOPS = {h: [tuple(c) for c in v["cells"]] for h, v in E1.items()}
    def cls(h):
        a, b = h.split("->"); ma, mb = NODE.match(a), NODE.match(b); x, y = int(mb[2]), int(mb[3])
        return (ma[1], int(ma[4]), int(ma[2]) - x, int(ma[3]) - y, mb[1], int(mb[4]), x)
    def site(h): m = NODE.match(h.split("->")[1]); return int(m[2]), int(m[3])
def dst(h): return h.split("->")[1]
def rel(s, c): return (c[0] - m9kpatch.F[s[0]], c[1] + PL[c[2]] - M._origin(s[1]))
def absc(s, r):
    u = r[1] + M._origin(s[1])
    for pl, st in sorted(PL.items(), key=lambda z: -z[1]):
        if u >= st: return (r[0] + m9kpatch.F[s[0]], u - st, pl)
# all measured codes (for claims and tied companions)
OWN = collections.defaultdict(set)
for l in gzip.open(W + "/m9k-run/codes/table_20dfaa0.jsonl.gz", "rt"):
    r = json.loads(l)
    for b in r["bits"] or []: OWN[tuple(b)].add(r["pip"])
for h, v in json.load(gzip.open(W + "/m9kh-run/m9k_codes_out_own.json.gz", "rt")).items():
    for b in v["cells"]: OWN[tuple(b)].add(h)
S1 = json.load(open(W + "/m9kin/contrast/step1.json"))["codes after (a) and (b)"]
for h, v in S1.items():
    for b in v["cells"]: OWN[tuple(b)].add(h)
for h, v in json.load(open(_a[4]))["hops"].items():
    for b in v["cells"]: OWN[tuple(b)].add(h)
for h, v in json.load(open("/home/kalle/claude-c10lp-workdir/rw106-run/chain/o36f/w36f_out_codes_own.json")).items():   # ramout: the RAM output codes too
    for b in v["cells"]: OWN[tuple(b[:3])].add(h)
for f in (W + "/m9kc-run/pilot_analysis.json", W + "/m9kc-run/ll_analysis.json"):
    for h, v in json.load(open(f))["hops"].items():
        for b in v.get("new cells") or []: OWN[tuple(b)].add(h)
CLAIM = {h: {c: sorted(p for p in OWN.get(c, ()) if dst(p) != dst(h)) for c in cs} for h, cs in HOPS.items()}
CLAIM = {h: {c: v for c, v in d.items() if v} for h, d in CLAIM.items()}
CLAIM = {h: d for h, d in CLAIM.items() if d}
claimants = {p for d in CLAIM.values() for v in d.values() for p in v}
print(len(HOPS), "hops;", len(CLAIM), "with claims;", len(claimants), "claimants", flush=True)
HOLD = [("/home/kalle/claude-c10lp-workdir/ram106-run/routes/B", "/home/kalle/claude-c10lp-workdir/c10lp-ram106/out/builds"), ("/home/kalle/claude-c10lp-workdir/ram106-run/routes/gB", "/home/kalle/claude-c10lp-workdir/ram106-run/force2"), ("/home/kalle/claude-c10lp-workdir/ram106-run/routes/fB", "/home/kalle/claude-c10lp-workdir/ram106-run/force"), ("/home/kalle/claude-c10lp-workdir/rw106-run/routes/wB", "/home/kalle/claude-c10lp-workdir/c10lp-rw106/out/builds"), ("/home/kalle/claude-c10lp-workdir/rw106-run/routes/wD", "/home/kalle/claude-c10lp-workdir/c10lp-rw106/out/builds"), ("/home/kalle/claude-c10lp-workdir/rw106-run/routes/wF", "/home/kalle/claude-c10lp-workdir/c10lp-rw106/out/builds"), ("/home/kalle/claude-c10lp-workdir/rw106-run/routes/wH", "/home/kalle/claude-c10lp-workdir/c10lp-rw106/out/builds")]
BASE = np.frombuffer(open(W + "/c10lp-brepl/out/lo_quartus_0000.rbf", "rb").read(), np.uint8)
os.chdir(W + "/c10lp-m9kread")
builds = []; NMEAS = None                   # (rbf, site str, our hops, drivers {dst: set(src)}, name, claimant hops)
for d_, wk in [("/home/kalle/claude-c10lp-workdir/ram106-run/routes/A", "/home/kalle/claude-c10lp-workdir/c10lp-ram106/out/builds"), ("/home/kalle/claude-c10lp-workdir/ram106-run/routes/gA", "/home/kalle/claude-c10lp-workdir/ram106-run/force2"), ("/home/kalle/claude-c10lp-workdir/ram106-run/routes/fA", "/home/kalle/claude-c10lp-workdir/ram106-run/force"), ("/home/kalle/claude-c10lp-workdir/rw106-run/routes/wA", "/home/kalle/claude-c10lp-workdir/c10lp-rw106/out/builds"), ("/home/kalle/claude-c10lp-workdir/rw106-run/routes/wC", "/home/kalle/claude-c10lp-workdir/c10lp-rw106/out/builds"), ("/home/kalle/claude-c10lp-workdir/rw106-run/routes/wE", "/home/kalle/claude-c10lp-workdir/c10lp-rw106/out/builds"), ("/home/kalle/claude-c10lp-workdir/rw106-run/routes/wG", "/home/kalle/claude-c10lp-workdir/c10lp-rw106/out/builds")] + HOLD:
    if (d_, wk) == HOLD[0]: NMEAS = len(builds)
    for f in sorted(glob.glob(d_ + ("/*-" + os.environ["RAM_COL"] + "_Y*.route.json" if os.environ.get("RAM_COL") else "/*.route.json"))):   # RAM_COL=X13: one column only
        d = json.load(open(f)); hs, cl = set(), set(); drv = collections.defaultdict(set)
        for p in d["paths"].values():
            ns = [n[0] for n in p]
            for a, b in zip(ns, ns[1:]):
                drv[b].add(a); h = f"{a}->{b}"
                if h in HOPS: hs.add(h)
                if h in claimants: cl.add(h)
        builds.append((read1.rbf_of(f, wk, d), d["design"].split(":")[2], hs, drv, os.path.basename(f)[:-11], cl))
print(len(builds), "builds", flush=True)
uses = collections.defaultdict(list); cuses = collections.defaultdict(list)
for i, b in enumerate(builds):
    for h in b[2]: uses[h].append(i)
    for h in b[5]: cuses[h].append(i)
acc = {}; accA = {}
for i, b in enumerate(builds):
    if not b[2] or not b[0]: continue
    a = np.frombuffer(open(b[0], "rb").read(), np.uint8) & ~BASE
    for h in b[2]:
        for D in ((acc, accA) if i < NMEAS else (acc,)):
            if h in D: np.bitwise_and(D[h], a, out=D[h])
            else: D[h] = a.copy()
print("ANDs done", flush=True)
nf = (len(BASE) - HDR) // FB
C = collections.defaultdict(list)
for h in acc: C[cls(h)].append(h)
rnd = random.Random(4028); keepin = {}                # h -> set of relative code cells left in the AND (controls)
ctlinfo = {}
for k, hs in C.items():
    codes = {frozenset(rel(site(h), c) for c in HOPS[h]) for h in hs}
    if len(codes) != 1 or len(next(iter(codes))) not in (2, 3): continue
    cc = sorted(next(iter(codes))); j = rnd.randrange(2); A, Bc = cc[j], cc[1 - j]
    drop = rnd.choice(sorted({site(h) for h in hs}))
    ctlinfo[k] = (A, Bc, drop)
    for h in hs: keepin[h] = {A} | ({Bc} if site(h) != drop else set())
def relset(h, a):
    s = site(h)
    fb = np.unpackbits(a[HDR:HDR + nf * FB].reshape(nf, FB, 1), axis=2, bitorder="little").astype(bool)
    code = set(HOPS[h]); kin = keepin.get(h, set())
    out = set()
    for f, b, p in zip(*np.nonzero(fb)):
        if b >= 253: continue
        c = (int(f), int(b), int(p)); r = rel(s, c)
        if c not in code or r in kin: out.add(r)
    return out
REL = {h: relset(h, acc[h]) for h in acc}
del acc
RELA = {h: relset(h, accA[h]) for h in accA}
del accA
print("relsets done", flush=True)
# candidates per class
cand = {}; candA = {}; info = {}
for k, hs in C.items():
    bys = collections.defaultdict(list)
    for h in hs: bys[site(h)].append(h)
    n = len(bys); tot = sum(len(uses[h]) for h in hs)
    codes_eq = len({frozenset(rel(site(h), c) for c in HOPS[h]) for h in hs}) == 1
    ok = n >= 3 and all(tot - len(uses[h]) >= 10 for h in hs)
    info[k] = {"sites": n, "pooled": ok, "codes equal": codes_eq}
    if not ok: continue
    cnt = collections.Counter()
    for s, l in bys.items():
        for r in set.intersection(*(REL[h] for h in l)): cnt[r] += 1
    cand[k] = {r: m for r, m in cnt.items() if m >= max(2, n - 1)}
    cntA = collections.Counter()
    for s, l in bys.items():
        if all(h in RELA for h in l):
            for r in set.intersection(*(RELA[h] for h in l)): cntA[r] += 1
    ex = set(ctlinfo[k][:2]) if k in ctlinfo else set()
    candA[k] = {r: m for r, m in cntA.items() if m >= max(2, n - 1) and r not in ex}
# rates: per class, per candidate, in builds at the class's sites: dest undriven / dest driven by another source
und = collections.defaultdict(lambda: collections.Counter()); oth = collections.defaultdict(lambda: collections.Counter())
nund = collections.Counter(); noth = collections.Counter()
bysite = collections.defaultdict(list)
for k, hs in C.items():
    if k in cand:
        for h in hs: bysite["X%d_Y%d" % site(h)].append((k, h))
claimtest = collections.defaultdict(lambda: [0, 0])
ownB = collections.defaultdict(collections.Counter); RA = collections.defaultdict(collections.Counter)    # (h, cell, claimant) -> [uses with dst undriven, cell set]
need = collections.defaultdict(list)
for h, d in CLAIM.items():
    for c, ps in d.items():
        for p in ps:
            for i in cuses.get(p, []): need[i].append((h, c, p))
for i, b in enumerate(builds):
    lst = bysite.get(b[1], []); cl = need.get(i, [])
    if (not lst and not cl) or not b[0]: continue
    r = np.frombuffer(open(b[0], "rb").read(), np.uint8)
    bit = lambda c: 0 if c is None else (r[HDR + c[0] * FB + c[1]] >> c[2]) & 1
    for k, h in lst:
        dv = b[3].get(dst(h), set()); src = h.split("->")[0]; s = site(h); side = "A" if i < NMEAS else "B"
        role = "und" if not dv else "oth" if src not in dv else "own"
        if role == "own":
            if side == "B" and candA[k]:
                ownB[h][None] += 1
                for rc in candA[k]: ownB[h][rc] += int(bit(absc(s, rc)))
            continue
        tgt, nn = (und, nund) if role == "und" else (oth, noth)
        nn[k] += 1
        for rc in cand[k]:
            if bit(absc(s, rc)): tgt[k][rc] += 1
        RA[(k, side, role)][None] += 1
        for rc in candA[k]: RA[(k, side, role)][rc] += int(bit(absc(s, rc)))
    for h, c, p in cl:
        if dst(h) in b[3]: continue
        t = claimtest[(h, c, p)]; t[0] += 1; t[1] += int(bit(c))
print("rates done", flush=True)
ctl = collections.Counter(); bysites = collections.Counter(); res = {}
for k, hs in C.items():
    if k not in cand:
        for h in hs: res[h] = {"pooled": False, **info[k]}
        continue
    rows = []
    for rc, m in sorted(cand[k].items()):
        u = und[k][rc] / nund[k] if nund[k] else None; o_ = oth[k][rc] / noth[k] if noth[k] else None
        rows.append({"cell": list(rc), "sites with it": m, "undriven rate": u, "rate with another source": o_,
                     "reading": "follows the destination (companion)" if o_ else "follows this hop (a third code cell?)" if o_ == 0 else "unknown"})
    if k in ctlinfo:
        A, Bc, _d = ctlinfo[k]
        for nm, cc in (("all sites", A), ("all but one", Bc)):
            back = any(x["cell"] == list(cc) and x["undriven rate"] == 0 for x in rows)
            ctl[f"{nm}: {'back' if back else 'lost'}"] += 1; ctl[f"{nm}, {info[k]['sites']} sites: {'back' if back else 'lost'}"] += 1
        rows = [x for x in rows if tuple(x["cell"]) not in (A, Bc)]
    surv = [x for x in rows if x["undriven rate"] == 0 or (x["undriven rate"] is None)]
    bysites[(info[k]["sites"], "survivors" if surv else "no survivor")] += 1
    for h in hs:
        s = site(h); sv = []
        for x in surv:
            c = absc(s, tuple(x["cell"])); tied = sorted(OWN.get(c, set()) - {h})[:3]
            sv.append({**x, "absolute (this site)": list(c or []), "cell of another hop's code": tied})
        third = []
        for rc in sorted(candA[k]):
            oa = RA[(k, "A", "oth")]
            if not oa[None] or oa[rc]: continue
            ua_ = RA[(k, "A", "und")]; ob = RA[(k, "B", "oth")]; ub_ = RA[(k, "B", "und")]
            nown = ownB[h][None]; sown = ownB[h][rc]
            ok = nown >= 3 and sown == nown and ob[rc] == 0 and ub_[rc] == 0 and ub_[None] > 0
            third.append({"cell": list(rc), "absolute (this site)": list(absc(s, rc) or []), "sites with it (measurement)": candA[k][rc],
                          "measurement: rate with another source": f"0/{oa[None]}", "measurement: undriven rate": f"{ua_[rc]}/{ua_[None]}",
                          "holdout: uses with it": f"{sown}/{nown}", "holdout: with another source": f"{ob[rc]}/{ob[None]}", "holdout: undriven": f"{ub_[rc]}/{ub_[None]}",
                          "retest": "pass" if ok else "fail" if nown >= 3 else "too few holdout uses"})
        res[h] = {"pooled": True, **info[k], "third cell (measurement-only selection, holdout retest)": third, "undriven builds at the class's sites": nund[k], "builds with another source": noth[k],
                  "always set (n-1 rule) with rates": rows, "surviving cells": sv}
# verdicts
E2 = {"_what": __doc__, "hops": {}}; vc = collections.Counter(); cc_ = collections.Counter()
for h in HOPS:
    U = uses.get(h, []); ua = [i for i in U if i < NMEAS]; ub = [i for i in U if i >= NMEAS]
    e = dict(E1[h]) if MODE == "out" else {"class code": [list(c) for c in HOPS[h]], "code source": E1[h]["source"], "sweep": E1[h]["sweep"], "dual max k/K": E1[h]["dual max k/K"], "K": E1[h]["dual K"]}
    e.pop("verdict", None); e.pop("reason", None)
    e["uses (measurement, holdout) in these builds"] = [len(ua), len(ub)]
    e["existence"] = {"witness (measurement)": builds[ua[0]][4] if ua else None, "witness (holdout)": builds[ub[0]][4] if ub else None}
    p = res.get(h, {"pooled": False}); e["pooled far test v2"] = p
    cls_ = []
    for c, ps in CLAIM.get(h, {}).items():
        for q in ps:
            t = claimtest.get((h, c, q), [0, 0])
            st = "no evidence" if t[0] == 0 else "supported" if t[1] else "contradicted"
            cls_.append({"cell": list(c), "claimant": q, "claimant uses with the destination undriven": t[0], "cell set there": t[1], "result": st})
            cc_[st] += 1
    if cls_: e["claims by other hops' measured codes"] = cls_
    ha, hb = (e["half-A uses"], e["half-B uses"]) if MODE == "out" else (len(ua), len(ub))
    r = None
    if MODE == "out":
        if hb < 3: r = "fewer than 3 holdout uses"
        elif e["sweep"] != "pass": r = "sweep flag"
        elif e["dual max k/K"] is None or e["dual max k/K"] > 0: r = "dual (all sites)"
    if r: pass
    elif any(x["result"] == "supported" for x in cls_): r = "a code cell is supported in another hop's code"
    elif p.get("third cell (measurement-only selection, holdout retest)"): r = "third cell (out as a 2-cell code)"
    elif not p["pooled"]: r = "class too small to pool (< 3 sites or < 10 other-site uses)"
    elif not p["codes equal"]: r = "codes differ between the sites of the class"
    elif p["surviving cells"]: r = "surviving cells (pooled, n-1 rule)"
    elif any(x["result"] == "no evidence" for x in cls_): r = "held: a claim by another hop's code is untested"
    elif ha < 10 or hb < 10: r = "thin"
    e["verdict"] = "in" if r is None else "thin" if r == "thin" else "out"
    if r and r != "thin": e["reason"] = r
    E2["hops"][h] = e; vc[(dst(h).split("_X")[0] if MODE == "in" else "", e["verdict"], e.get("reason", ""))] += 1
E2["counts"] = {": ".join(x for x in k if x): n for k, n in sorted(vc.items())}
E2["controls"] = dict(ctl); E2["claims"] = dict(cc_)
E2["classes by sites"] = {f"{a} sites, {b}": n for (a, b), n in sorted(bysites.items())}
E2["classes"] = {"pooled": len(cand), "not pooled": len(C) - len(cand), "pooled with codes differing": sum(1 for k in cand if not info[k]["codes equal"])}
print(json.dumps({k: E2[k] for k in ("counts", "controls", "claims", "classes", "classes by sites")}, indent=1))
json.dump(E2, gzip.open(OUTF, "wt"), indent=0)
