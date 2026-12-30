#!/usr/bin/env python3
"""mapping/m9kholdout.py: m9k-holdout (#106): held-out sweep + dual of the 2-cell M9K output codes.

The codes (results/m9kroutes/m9k_codes_out_own.json.gz: mapping/m9kcodes.py on the 17,248-build corpus, then
mapping/m9kown.py) were measured as "set in every use, clear where undriven", so a sweep or dual on those builds passes by
construction (Kepler, #106 comment 8233601975).  This tests them on NEW builds only (mapping/m9kroutes2.py, fresh seeds).

Codes under test: the output codes with exactly 2 cells and >= 10 uses (4,045), as CLASS codes: per (kind, column, y mod 4)
(mapping/m9kconsist.py --ymod4: kind = source kind + I, destination kind + I, offset; relative cells = (frame, plane-
unrolled byte) minus the destination LAB's origin, or the LAB left of the block in the destination row) the majority
relative code over the 2-cell codes, placed at each site.  Where a site's own relative code equals its class's, the
placed class code is the site's own code.  Held out and reported apart:
  - "uncertified other": 2-cell codes with a cell that the table (export_bits) gives to an UNCERTIFIED PIP into another
    destination (Kepler's 9);
  - "deviating": sites whose relative code differs from the class majority (Kepler's 6): tested with BOTH the class code
    and the site's own code.
Sweep, per hop on the new builds: pass = >= 3 uses and every code cell set in every use; flag = a cell clear in any use;
too few = < 3 uses.
Dual, per hop and cell on the new builds: k/K over the builds at the hop's site (the build's placed block) where the
destination is undriven (in no path of the build's route record); cells set in the baseline build are excepted (counted).
Buckets as README_dual (#77): max k/K = 0, (0, 0.1%], (0.1%, 1%], (1%, 10%], > 10%; K = 0 is "no undriven build", not a
pass; hops with K >= 10 are counted.
Controls: (a) >= 20 seeded wrong codes for the sweep: one cell of a passing hop moved one frame (seed 106), must be
flagged; (b) >= 10 seeded codes for the dual: one cell of a hop with K >= 10 moved onto a non-baseline cell set in most
undriven builds at its site (within +-2 frames / +-4 bytes of the code), must come out > 1%.
Local: the .rbf stay on disk; the output holds hop names, cells and counts.
  M9KH_ROUTES=dir:dir  M9KH_WORK=dir:dir  M9KH_CODES=m9k_codes_out_own.json.gz  M9KH_TABLE=table.jsonl.gz
  M9KH_OUT=holdout.json  python3 mapping/m9kholdout.py"""
import json, glob, os, sys, re, gzip, random, collections
import numpy as np
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); os.chdir(HERE)
sys.path[:0] = ["lib", "flow", "mapping"]; os.environ["C10LP_GOALD"] = "1"
import basegen, lutpos
PL = lutpos.PLANE_START; HDR, FB = 32, 255
DS = os.environ["M9KH_ROUTES"].split(":"); WORK = os.environ["M9KH_WORK"].split(":")
CODES = os.environ["M9KH_CODES"]; TABLE = os.environ["M9KH_TABLE"]; OUT = os.environ.get("M9KH_OUT", "out/m9k_holdout.json")
P = re.compile(r"(.*)_X(\d+)_Y(\d+)_N\d+_I(\d+)")
O = {xy: (f, b) for xy, f, b in basegen.labs()}

# ---- codes, the uncertified-other set, classes --------------------------------------------------------------------
src = json.load(gzip.open(CODES, "rt")); hops = src.get("hops", src)
two = {h: v for h, v in hops.items() if v["uses"] >= 10 and len(v["cells"]) == 2}
owners = collections.defaultdict(list)                    # cell -> uncertified PIPs (with bits)
for line in gzip.open(TABLE, "rt"):
    r = json.loads(line)
    if r["bits"] and r["status"].startswith("not"):
        for b in r["bits"]: owners[tuple(b)].append(r["pip"])
unc = {}
for h, v in two.items():
    d = h.split("->")[1]
    o = sorted({p for c in v["cells"] for p in owners.get(tuple(c[:3]), ()) if p.split("->")[1] != d})
    if o: unc[h] = o
def key_rel(h, cells):
    u, w = h.split("->"); a, b = P.match(u), P.match(w)
    sx, sy, dx, dy = int(a.group(2)), int(a.group(3)), int(b.group(2)), int(b.group(3))
    org = O.get((dx, dy)) or O.get((sx - 1, dy))
    if not org: return None, None, None
    f0, b0 = org
    rel = frozenset((c[0] - f0, c[1] + PL[c[2]] - b0) for c in cells)
    return (a.group(1), a.group(4), b.group(1), b.group(4), dx - sx, dy - sy, f"X{sx}", dy % 4), rel, org
cls = collections.defaultdict(dict); info = {}
for h, v in two.items():
    k, rel, org = key_rel(h, v["cells"])
    if k is None: continue
    cls[k][h] = rel; info[h] = (k, rel, org)
major = {}; dev = []
for k, s in cls.items():
    cnt = collections.Counter(s.values()); maj, n = cnt.most_common(1)[0]
    major[k] = (maj, len(cnt) > 1 and list(cnt.values()).count(n) > 1)          # (majority, tie)
    for h, rel in s.items():
        if rel != maj: dev.append(h)
def place(h, rel):
    """A relative code at hop h's site as (frame, byte, bit) cells; an unrolled position that two planes can hold (the
    plane wrap) takes the candidate in the site's own code if any, else the one with byte < 251."""
    _k, _r, (f0, b0) = info[h]; own = {tuple(c[:3]) for c in two[h]["cells"]}; out = []
    for df, du in sorted(rel):
        u = b0 + du; cand = [(f0 + df, u - s, p) for p, s in PL.items() if 0 <= u - s < FB]
        pick = [c for c in cand if c in own] or [c for c in cand if c[1] < 251] or cand
        out.append(pick[0])
    return sorted(out)
tests = {}                                               # test name -> (hop, cells, group)
for h in info:
    if h in unc: continue
    k, rel, _ = info[h]
    if h in dev:
        tests["class:" + h] = (h, place(h, major[k][0]), "deviating site, class code")
        tests["own:" + h] = (h, sorted(tuple(c[:3]) for c in two[h]["cells"]), "deviating site, own code")
    else:
        tests[h] = (h, place(h, rel), "class code (= the site's own)")
for h in unc:
    tests["uncertified-other:" + h] = (h, sorted(tuple(c[:3]) for c in two[h]["cells"]), "held out: cell of an uncertified PIP elsewhere")
print(len(two), "2-cell codes (>= 10 uses);", len(unc), "share a cell with an uncertified PIP elsewhere;", len(dev),
      "deviating sites;", sum(1 for k in major if major[k][1]), "classes with a tied majority;", len(info), "placed", flush=True)

# ---- new builds ---------------------------------------------------------------------------------------------------
def rbf_path(d):
    names = [d["build"] + ".rbf"] if "build" in d else []
    _, l, s, r = d["design"].split(":")[:4]
    if "pins" in d: names.append(f"c10_016__rom2-{l}-{s}-{r}__{d['pins']}.rbf")
    if "job" in d: names.append(d["job"] + ".rbf")
    for w in WORK:
        for n in names:
            if os.path.exists(os.path.join(w, n)): return os.path.join(w, n)
    return None
BASE = np.frombuffer(open("out/lo_quartus_0000.rbf", "rb").read(), np.uint8)
B, site, dsts, miss = [], [], [], 0
use = collections.defaultdict(list)
for f in sorted(g for D in DS for g in glob.glob(D + "/*.route.json")):
    d = json.load(open(f)); rb = rbf_path(d)
    if not rb: miss += 1; continue
    i = len(B); hs, ds = set(), set()
    for p in d["paths"].values():
        ns = [n[0] for n in p]
        for a, b in zip(ns, ns[1:]): hs.add(f"{a}->{b}"); ds.add(b)
    for x in hs:
        if x.startswith("M4K_BUFFER"): use[x].append(i)
    B.append(np.frombuffer(open(rb, "rb").read(), np.uint8)); site.append(d["design"].split(":")[2]); dsts.append(ds)
print(len(B), "new builds,", miss, "without .rbf", flush=True)
def bit(i, c): return (int(B[i][HDR + c[0] * FB + c[1]]) >> c[2]) & 1
def base_set(c): return (int(BASE[HDR + c[0] * FB + c[1]]) >> c[2]) & 1
und_cache = {}
def undriven(h):
    v = h.split("->")[1]; idx = use.get(h, [])
    s = collections.Counter(site[i] for i in idx).most_common(1)[0][0] if idx else "X%s_Y%s" % P.match(h.split("->")[0]).group(2, 3)
    if (v, s) not in und_cache: und_cache[(v, s)] = [i for i in range(len(B)) if site[i] == s and v not in dsts[i]]
    return und_cache[(v, s)], s
def sweep(h, cells):
    idx = use.get(h, [])
    if len(idx) < 3: return "too few", len(idx), None
    clear = [list(c) for c in cells if any(not bit(i, c) for i in idx)]
    return ("flag" if clear else "pass"), len(idx), clear
def dual(h, cells):
    und, s = undriven(h); K = len(und); per = []
    for c in cells:
        if base_set(c): per.append({"cell": list(c), "baseline": True}); continue
        k = sum(bit(i, c) for i in und); per.append({"cell": list(c), "k": k, "K": K})
    live = [p for p in per if not p.get("baseline")]
    mx = max((p["k"] / K for p in live), default=None) if K else None
    return per, K, mx, s
def bucket(mx, K, live):
    if not live: return "no live cell"
    if K == 0: return "K = 0 (no undriven build)"
    return "0" if mx == 0 else "(0, 0.1%]" if mx <= 0.001 else "(0.1%, 1%]" if mx <= 0.01 else "(1%, 10%]" if mx <= 0.1 else "> 10%"

res = {}; tab = collections.defaultdict(collections.Counter); dtab = collections.defaultdict(collections.Counter)
for name, (h, cells, grp) in sorted(tests.items()):
    sv, n, clear = sweep(h, cells); per, K, mx, s = dual(h, cells)
    live = [p for p in per if not p.get("baseline")]
    r = {"hop": h, "group": grp, "cells": [list(c) for c in cells], "site": s, "uses (new builds)": n, "sweep": sv,
         "dual": per, "K": K, "dual max k/K": mx, "dual bucket": bucket(mx, K, live)}
    if clear: r["cells clear in some use"] = clear
    if grp.startswith("deviating"): r["site's own code"] = sorted(tuple(c[:3]) for c in two[h]["cells"])
    res[name] = r; tab[grp][sv] += 1; dtab[grp][r["dual bucket"]] += 1
nbase = sum(1 for r in res.values() for p in r["dual"] if p.get("baseline"))
nK10 = sum(1 for r in res.values() if r["K"] >= 10)

# ---- controls -----------------------------------------------------------------------------------------------------
rnd = random.Random(106)
pas = sorted(n for n, r in res.items() if r["sweep"] == "pass" and r["group"].startswith("class code"))
ca = {}
for n in rnd.sample(pas, min(24, len(pas))):
    h = res[n]["hop"]; cells = [tuple(c) for c in res[n]["cells"]]; j = rnd.randrange(len(cells))
    m = (cells[j][0] + 1, cells[j][1], cells[j][2])
    if m in cells: m = (cells[j][0] - 1, cells[j][1], cells[j][2])     # (31 Dec) a move onto another cell of the code is no wrong code
    if m in cells: continue
    cells[j] = m
    sv, k_, clear = sweep(h, cells); ca["SEED:" + n] = {"cells": [list(c) for c in cells], "sweep": sv}
okA = len(ca) >= 20 and all(c["sweep"] == "flag" for c in ca.values())
cb = {}
k10 = sorted(n for n, r in res.items() if r["K"] >= 10 and r["group"].startswith("class code"))
for n in rnd.sample(k10, min(40, len(k10))):
    if len(cb) >= 12: break
    h = res[n]["hop"]; cells = [tuple(c) for c in res[n]["cells"]]; und, s = undriven(h)
    best = None
    # (31 Dec) the first run's +-2 frame / +-4 byte search found no cell set in most undriven builds: search +-40 frames, all
    # bytes, vectorised over the same-site undriven builds
    if und:
        f0 = max(0, min(c[0] for c in cells) - 40); f1 = min((len(BASE) - HDR) // FB, max(c[0] for c in cells) + 41)
        st = np.stack([B[i][HDR + f0 * FB: HDR + f1 * FB] for i in und])
        cnt = np.unpackbits(st[..., None], axis=-1, bitorder="little").sum(axis=0).reshape(f1 - f0, FB, 8)
        bb = np.unpackbits(BASE[HDR + f0 * FB: HDR + f1 * FB][..., None], axis=-1, bitorder="little").reshape(f1 - f0, FB, 8).astype(bool)
        cnt[bb] = 0; cnt[:, 253:, :] = 0
        for c in cells:
            if f0 <= c[0] < f1: cnt[c[0] - f0, c[1], c[2]] = 0
        f, by, pl = np.unravel_index(int(cnt.argmax()), cnt.shape)
        if cnt[f, by, pl] > len(und) / 2: best = ((int(f0 + f), int(by), int(pl)), int(cnt[f, by, pl]))
    if not best: continue
    j = rnd.randrange(len(cells)); cells[j] = best[0]
    per, K, mx, s = dual(h, cells); cb["SEED:" + n] = {"cells": [list(c) for c in cells], "K": K, "dual max k/K": mx, "fails (> 1%)": mx is not None and mx > 0.01}
okB = len(cb) >= 10 and all(c["fails (> 1%)"] for c in cb.values())
summary = {"2-cell codes (>= 10 uses)": len(two), "held out, uncertified other": len(unc), "deviating sites": len(dev),
           "tests": len(tests), "new builds": len(B), "builds without .rbf": miss,
           "sweep": {g: dict(c) for g, c in tab.items()}, "dual": {g: dict(c) for g, c in dtab.items()},
           "dual cells set in the baseline (excepted)": nbase, "tests with K >= 10": nK10,
           "control A (sweep, seeded one-frame moves)": f"{sum(c['sweep'] == 'flag' for c in ca.values())}/{len(ca)} flagged: " + ("PASS" if okA else "FAIL"),
           "control B (dual, seeded always-set cell)": f"{sum(c['fails (> 1%)'] for c in cb.values())}/{len(cb)} > 1%: " + ("PASS" if okB else "FAIL")}
print(json.dumps(summary, indent=1))
json.dump({"summary": summary, "uncertified other": unc, "deviating": sorted(dev), "tests": res, "control A": ca, "control B": cb},
          open(OUT, "w"), indent=0)
