"""mapping/m9kcodes.py: F2 step 1 (#106): block-route codes from an M9K route corpus (mapping/m9kroutes*.py), measured
inside the destination's driver-mux window (the cells the model's codes for the destination's other sources use, +-2
frames / bytes): per block hop, the cells set in every build that uses it, minus those set in builds where the
destination is undriven. Local; only the codes (cell lists) and counts leave.
  M9KC_ROUTES=dir(s, ':'-separated) M9KC_WORK=work dir with the .rbf  M9KC_OUT=codes.json  python3 mapping/m9kcodes.py"""
import json, glob, os, sys, collections, gzip
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); os.chdir(HERE)
sys.path[:0] = ["lib", "flow", "mapping"]; os.environ["C10LP_GOALD"] = "1"
import switchmodel as S
m = S.Model()
R = os.environ.get("M9KC_WORK", "out/tmp/rcf_m9k"); DS = os.environ.get("M9KC_ROUTES", "out/m9kroutes").split(":")
routed = json.load(gzip.open("out/exists_hops.json.gz", "rt"))["routed"]
srcs = collections.defaultdict(list)
for h in routed:
    u, v = h.split("->"); srcs[v].append(u)
win = {}
def window(v):
    if v not in win:
        cells = [c for u in srcs.get(v, [])[:40] for c in (m.bits(u, v) or [])]
        if not cells: win[v] = None
        else:
            fs = [c[0] for c in cells]; bs = [(c[1], c[2]) for c in cells]
            win[v] = (min(fs) - 2, max(fs) + 2, {c[1] for c in cells} | {c[1] + d for c in cells for d in (-2, -1, 1, 2)})
    return win[v]
base = open("out/lo_quartus_0000.rbf", "rb").read()
builds = []; bsite = []
for f in sorted(g for D in DS for g in glob.glob(D + "/*.route.json")):
    d = json.load(open(f)); _, l, s, r = d["design"].split(":")[:4]
    if "build" in d:
        rb = os.path.join(R, d["build"] + ".rbf")   # m9kroutes2.py records since rom2p: the build's own name
    elif "pins" in d:
        # m9kroutes2.py records: "job" has ':' and ',' replaced, so it is not the build's name; the .rbf is named after
        # xdev's Job name, which keeps the pin set as is. No fallback to the fixed-pin build: at the pilot's sites that
        # is another build (same design, pins "vidor")
        rb = os.path.join(R, f"c10_016__rom2-{l}-{s}-{r}__{d['pins']}.rbf")
    else:
        rb = os.path.join(R, d["job"] + ".rbf") if "job" in d else ""
        if not os.path.exists(rb): rb = os.path.join(R, f"c10_016__rom2-{l}-{s}-{r}__vidor.rbf")
    if not os.path.exists(rb): print("no .rbf:", rb, file=sys.stderr); continue
    hops, dsts = set(), set()
    for p in d["paths"].values():
        ns = [n[0] for n in p]
        for a, b in zip(ns, ns[1:]): hops.add(f"{a}->{b}"); dsts.add(b)
    builds.append((hops, dsts, open(rb, "rb").read()))
    bsite.append(s)
def cellset(rbf, w):
    f0, f1, bytes_ = w; out = set()
    for f in range(f0, f1 + 1):
        o = 32 + f * 255
        for i in bytes_:
            if 0 <= i < 255:
                x = rbf[o + i] & ~base[o + i]
                for p in range(8):
                    if x >> p & 1: out.add((f, i, p))
    return out
use = collections.defaultdict(list)
for i, (h, _d, _b) in enumerate(builds):
    for x in h:
        if x.startswith("M4K_BUFFER"): use[x].append(i)
res = {}; nowin = 0
for h, idx in use.items():
    v = h.split("->")[1]; w = window(v)
    if not w: nowin += 1; continue
    inter = set.intersection(*(cellset(builds[i][2], w) for i in idx))
    und = [cellset(b, w) for (hh, dd, b) in builds if v not in dd][:300]
    if und: inter -= set().union(*und)
    res[h] = {"uses": len(idx), "cells": sorted(inter)}
print(len(builds), "builds;", len(res), "hops measured;", nowin, "without a window")
c = collections.Counter((min(v["uses"], 10) >= 3, len(v["cells"])) for v in res.values())
print("(>=3 uses, code size):", sorted(c.items())[:20])
json.dump(res, open(os.environ.get("M9KC_OUT", "out/m9kcodes.json"), "w"))
# control (seeded wrong code, #106): for 5 real hops with >= 10 uses, a fake hop whose builds are as many builds drawn
# (seed 106) from the builds AT THE SAME SITE that do not use the hop, measured in its window by the same rule; it must
# come out empty.  Written next to the codes (<M9KC_OUT>_control.json), so the codes file is unchanged.
import random
rnd = random.Random(106); ctl = {}
for h in rnd.sample(sorted(x for x in res if res[x]["uses"] >= 10), min(5, sum(v["uses"] >= 10 for v in res.values()))):
    v = h.split("->")[1]; w = window(v); u = set(use[h]); site = bsite[use[h][0]]
    pool = [i for i in range(len(builds)) if bsite[i] == site and i not in u]
    if len(pool) < 3: continue
    idx = rnd.sample(pool, min(res[h]["uses"], len(pool)))
    inter = set.intersection(*(cellset(builds[i][2], w) for i in idx))
    und = [cellset(b, w) for (hh, dd, b) in builds if v not in dd][:300]
    if und: inter -= set().union(*und)
    ctl["CONTROL:" + h] = {"uses": len(idx), "cells": sorted(inter)}
ok = all(not c["cells"] for c in ctl.values())
print("control", "PASS (all empty)" if ok else "FAIL", [len(c["cells"]) for c in ctl.values()])
json.dump({"control": ctl, "control_pass": ok}, open(os.environ.get("M9KC_OUT", "out/m9kcodes.json").replace(".json", "") + "_control.json", "w"))
