#!/usr/bin/env python3
"""M9K input one-cell codes (31 Dec, Tycho; Kepler checks/m9k106 in_entry_20261231.json e713f44, section "look at:
one-cell code; the line has measured 2-cell codes but none contains the cell", 296 hops R4/C4 -> LOCAL_INTERCONNECT at
X13/X25).  Is the single cell the whole code, or is a second cell hidden because something else also sets it in undriven
builds?  Same method and output format as edgec4/onecell.py (dca6a9c):
 per hop, on the MEASUREMENT builds (17,248): AND over all its uses of the raw bits beyond the baseline, in a window
 around the line's mux (code frame -10 .. +10, all bytes), with the cells explained by other routed switches removed per
 build (cells of any measured code - table 20dfaa0 any status, output codes, input step-1/contrast codes - of a hop
 routed in that build, other than this hop), WITHOUT the undriven subtraction; the code cell excluded;
 every remaining cell's rate in up to 300 measurement builds at the same site with the destination undriven;
 "lost-cell candidates" = set in 100% of uses and in 0-60% of the undriven builds;
 retest on the m9k-holdout builds: the candidate in all holdout uses (>= 3) and its holdout undriven rate <= 60%;
 per hop: "flagged" (a candidate passes the retest; the cell is listed), "clean" (no candidate, or none passes),
 "too few holdout uses" (a candidate, < 3 holdout uses).
 class repetition as in onecell.py (class key of the input entry; relative cell to the destination's site).
Control: the 2-cell codes into the same lines (Kepler's list) with one cell hidden: the hidden cell must be flagged.
   onecell_in.py OUT.json"""
import sys, os, json, gzip, glob, collections, re, random
import numpy as np
W = "/home/kalle/claude-c10lp-workdir"; HDR, FB = 32, 255
K = json.load(open(sys.argv[2] if len(sys.argv) > 2 else "/tmp/claude-1001/s/544457267977/scratchpad/kin.json"))
SEC = [k for k in K if k.startswith("look at: one-cell code")][0]
OUTF = os.path.abspath(sys.argv[1])
sys.path.insert(0, W + "/m9kread"); os.environ["C10LP_GOALD"] = "1"; _a = sys.argv; sys.argv = ["x"]; import read1; sys.argv = _a
import m9kpatch
M = read1.M; PL = {7: 0, 6: 251, 5: 502, 4: 753, 3: 1005, 2: 1257, 1: 1509, 0: 1761}
NODE = re.compile(r"(\w+?)_X(\d+)_Y(\d+)_N0_I(\d+)$")
ONE = {h: [tuple(c) for c in v["code"]] for h, v in K[SEC].items()}
TWO = {}
for h, v in K[SEC].items():
    for code, g in v["2-cell codes into the line"]: TWO[g] = [tuple(c) for c in code]
rnd = random.Random(296); hidden = {}; CODES = {}
for h, c in ONE.items(): CODES[h] = set(c)
for g, c in TWO.items():
    j = rnd.randrange(2); hidden[g] = c[j]; CODES["CTL:" + g] = {c[1 - j]}
def real(h): return h.split(":")[-1]
OWN = collections.defaultdict(set)
for l in gzip.open(W + "/m9k-run/codes/table_20dfaa0.jsonl.gz", "rt"):
    r = json.loads(l)
    for b in r["bits"] or []: OWN[r["pip"]].add(tuple(b))
for h, v in json.load(gzip.open(W + "/m9kh-run/m9k_codes_out_own.json.gz", "rt")).items(): OWN[h] |= {tuple(b) for b in v["cells"]}
for h, v in json.load(open(W + "/m9kin/contrast/step1.json"))["codes after (a) and (b)"].items(): OWN[h] |= {tuple(b) for b in v["cells"]}
for f in (W + "/m9kc-run/pilot_analysis.json", W + "/m9kc-run/ll_analysis.json"):
    for h, v in json.load(open(f))["hops"].items(): OWN[h] |= {tuple(b) for b in v.get("new cells") or []}
for h, c in ONE.items(): OWN[h] |= set(c)
def win(h):
    fs = [c[0] for c in (ONE.get(real(h)) or TWO[real(h)])]; return min(fs) - 10, max(fs) + 11
HOLD = [(W + "/c10lp-m9kh/out/m9kroutes2h", W + "/c10lp-m9kh/out/tmp/rcf_m9k2h"), (W + "/c10lp-m9kh/out/m9kroutes2ph", W + "/c10lp-m9kh/out/tmp/rcf_m9kph")]
BASE = np.frombuffer(open(W + "/c10lp-brepl/out/lo_quartus_0000.rbf", "rb").read(), np.uint8)
want = set(ONE) | set(TWO); dsts = {h.split("->")[1] for h in want}
os.chdir(W + "/c10lp-m9kread")
builds = []; NMEAS = None
for d_, wk in read1.SRC + HOLD:
    if (d_, wk) == HOLD[0]: NMEAS = len(builds)
    for f in sorted(glob.glob(d_ + "/*.route.json")):
        d = json.load(open(f)); hs = set(); ds = set()
        for p in d["paths"].values():
            ns = [n[0] for n in p]
            for a, b in zip(ns, ns[1:]): hs.add(f"{a}->{b}"); ds.add(b)
        builds.append((read1.rbf_of(f, wk, d), d["design"].split(":")[2], hs, ds))
print(len(builds), "builds", flush=True)
names = sorted(CODES)
uses = {h: [i for i, b in enumerate(builds) if real(h) in b[2]] for h in names}
acc = {}
for i, b in enumerate(builds):
    if i >= NMEAS: break
    hs_here = [h for h in names if real(h) in b[2]]
    if not hs_here or not b[0]: continue
    a = np.frombuffer(open(b[0], "rb").read(), np.uint8) & ~BASE
    expl = collections.defaultdict(set)
    for g in b[2]:
        for c in OWN.get(g, ()): expl[c].add(g)
    for h in hs_here:
        f0, f1 = win(h); w = a[HDR + f0 * FB: HDR + f1 * FB].copy()
        for c, gs in expl.items():
            if f0 <= c[0] < f1 and (gs - {real(h)}): w[(c[0] - f0) * FB + c[1]] &= ~np.uint8(1 << c[2])
        acc[h] = w if h not in acc else acc[h] & w
cand = {}
for h, w in acc.items():
    f0, f1 = win(h)
    fb = np.unpackbits(w.reshape(f1 - f0, FB, 1), axis=2, bitorder="little").astype(bool)
    cand[h] = [(int(f0 + f), int(b), int(p)) for f, b, p in zip(*np.nonzero(fb)) if b < 253 and (int(f0 + f), int(b), int(p)) not in CODES[h]]
def site(h): m = NODE.match(real(h).split("->")[1]); return f"X{m[2]}_Y{m[3]}"
undA = {}; undB = {}
for h in names:
    s = site(h); d = real(h).split("->")[1]
    ia = [i for i in range(NMEAS) if builds[i][1] == s and d not in builds[i][3]]
    undA[h] = rnd.sample(ia, min(300, len(ia)))
    undB[h] = [i for i in range(NMEAS, len(builds)) if builds[i][1] == s and d not in builds[i][3]]
need = collections.defaultdict(list)
for h in names:
    for i in undA[h]: need[i].append((h, "uA"))
    for i in uses[h]:
        if i >= NMEAS: need[i].append((h, "B"))
    for i in undB[h]: need[i].append((h, "uB"))
cnt = collections.defaultdict(collections.Counter)
for i, lst in need.items():
    if not builds[i][0]: continue
    r = np.frombuffer(open(builds[i][0], "rb").read(), np.uint8)
    for h, kind in lst:
        cnt[(h, kind)][None] += 1
        for c in cand.get(h, ()):
            if (r[HDR + c[0] * FB + c[1]] >> c[2]) & 1: cnt[(h, kind)][c] += 1
NODEK = lambda h: (lambda ma, mb: (ma[1], int(ma[4]), int(ma[2]) - int(mb[2]), int(ma[3]) - int(mb[3]), mb[1], int(mb[4]), int(mb[2]), int(mb[3]) % 4))(NODE.match(h.split("->")[0]), NODE.match(h.split("->")[1]))
def relc(h, c):
    mb = NODE.match(h.split("->")[1]); return (c[0] - m9kpatch.F[int(mb[2])], c[1] + PL[c[2]] - M._origin(int(mb[3])))
res = {}; summ = collections.Counter()
for h in names:
    nA = cnt[(h, "uA")][None]; nB = cnt[(h, "uB")][None]; uB = [i for i in uses[h] if i >= NMEAS]
    sev = [[list(c), cnt[(h, "uA")][c]] for c in cand.get(h, [])]
    lost = [c for c in cand.get(h, []) if nA and cnt[(h, "uA")][c] / nA <= 0.60]
    rt = []
    for c in lost:
        ok = len(uB) >= 3 and cnt[(h, "B")][c] == len(uB) and (nB == 0 or cnt[(h, "uB")][c] / nB <= 0.60)
        rt.append({"cell": list(c), "measurement undriven": f"{cnt[(h, 'uA')][c]}/{nA}", "holdout uses with it": f"{cnt[(h, 'B')][c]}/{len(uB)}",
                   "holdout undriven": f"{cnt[(h, 'uB')][c]}/{nB}", "retest": "pass" if ok else "too few holdout uses" if len(uB) < 3 else "fail"})
    v = "flagged" if any(x["retest"] == "pass" for x in rt) else "too few holdout uses" if any(x["retest"] == "too few holdout uses" for x in rt) else "clean"
    res[h] = {"uses": len(uses[h]) - len(uB), "holdout uses": len(uB), "undriven": nA, "set in every use": sev,
              "lost-cell candidates (100% of uses, 1-60% undriven)": [[list(c), cnt[(h, "uA")][c]] for c in lost],
              "holdout retest": rt, "verdict": v, "flagged cells": [x["cell"] for x in rt if x["retest"] == "pass"]}
    if not h.startswith("CTL:"): summ[v] += 1
bycls = collections.defaultdict(lambda: collections.defaultdict(set)); members = collections.defaultdict(set)
for h in ONE:
    k = NODEK(h); members[k].add(h)
    for c in res[h]["flagged cells"]: bycls[k][relc(h, tuple(c))].add(h)
for h in ONE:
    k = NODEK(h); rep = [r for r, s in bycls[k].items() if h in s and (len(s) >= 2 or len(members[k]) == 1)]
    res[h]["repeating across the class"] = [list(r) for r in rep]; res[h]["class sites"] = len(members[k])
    res[h]["at every site of the class"] = [list(r) for r, s in bycls[k].items() if h in s and len(members[k]) >= 2 and s == members[k]]
ctl = {g: {"hidden": list(hidden[g]), "flagged": list(hidden[g]) in res["CTL:" + g]["flagged cells"], "verdict": res["CTL:" + g]["verdict"],
           "uses": res["CTL:" + g]["uses"], "holdout uses": res["CTL:" + g]["holdout uses"]} for g in TWO}
cc = collections.Counter("flagged" if v["flagged"] else v["verdict"] for v in ctl.values())
S = {"one-cell input codes": len(ONE), "by outcome": dict(summ), "control (hidden cell of a 2-cell code into the same line flagged)": f"{cc['flagged']}/{len(ctl)}",
     "control outcomes": dict(cc)}
print(json.dumps(S, indent=1))
json.dump({"_what": __doc__, "summary": S, "control": ctl, "hops": {h: v for h, v in res.items() if not h.startswith("CTL:")}}, open(OUTF, "w"), indent=0)
