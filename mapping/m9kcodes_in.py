"""mapping/m9kcodes_in.py: F2 (#106): input-side block-route codes from an M9K route corpus (mapping/m9kroutes2.py,
rom2 and rom2p builds): hops INTO the block, i.e. into M4K_* inputs or into the local interconnect of the M9K columns
X13 / X25 (no LABs there; the address and data inputs arrive there).

The model has no codes for these destinations, so the window is the destination tile itself: the M9K column's frames
(between the LAB columns either side: X13 = frames 506..802, X25 = 1178..1470) at the site's rows +-2, in the same
plane-unrolled byte units as lutpos.ROW / basegen.labs().  Rule as mapping/m9kcodes.py: per hop, the window cells set in
every build that uses it, minus those set in builds where the destination is undriven.  The undriven builds are taken
from the same site first (the block is placed and its ROM contents are in the window there), then from other sites.

Control (seeded wrong code): for a real input hop h with >= 10 uses, a fake hop "CONTROL:<h>" whose builds are the same
number of builds drawn at random (seeded) from the builds AT THE SAME SITE that do not use h, measured in h's window by the same rule.  It must
come out empty (no cells); a non-empty control means the rule finds codes that are not there, and the run is not usable.

Local; only the codes (cell lists), counts and the control result leave.
  M9KC_ROUTES=dir(s, ':'-separated)  M9KC_WORK=dir(s) with the .rbf (':'-separated)  M9KC_OUT=codes_in.json
  M9KC_MIN=1 (min uses to measure)  python3 mapping/m9kcodes_in.py"""
import json, glob, os, sys, re, random, collections
import numpy as np
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); os.chdir(HERE)
sys.path[:0] = ["lib", "flow", "mapping"]; os.environ["C10LP_GOALD"] = "1"
import lutpos
import routemap as R

DS = os.environ.get("M9KC_ROUTES", "out/m9kroutes2").split(":")
WORK = os.environ.get("M9KC_WORK", "out/tmp/rcf_m9k2").split(":")
OUT = os.environ.get("M9KC_OUT", "out/m9kcodes_in.json")
MIN = int(os.environ.get("M9KC_MIN", "1"))
FB = 255; HDR = 32

def col_frames(x):
    """The frames of an M9K column x: after the LAB column x-1 (35 frames), up to the LAB column x+1."""
    a, b = R._col_frame(x - 1), R._col_frame(x + 1)
    return a + 35, b                      # [f0, f1)

def unrolled_range(y):
    """Rows y-2..y+2 as [u0, u1) in plane-unrolled byte units (byte + PLANE_START[bit]); a row is 70 units high."""
    rows = [r for r in range(y - 2, y + 3) if r in lutpos.ROW]
    us = [lutpos.ROW[r][0] + lutpos.PLANE_START[lutpos.ROW[r][1]] for r in rows]
    return min(us), max(us) + 70

PLANE = np.array([lutpos.PLANE_START[b] for b in range(8)])
_mask = {}
def window(x, y):
    """(f0, f1, mask[frames, 255, 8]) for the M9K site (x, y)."""
    if (x, y) not in _mask:
        f0, f1 = col_frames(x); u0, u1 = unrolled_range(y)
        u = np.arange(FB)[:, None] + PLANE[None, :]
        m = (u >= u0) & (u < u1)
        _mask[(x, y)] = (f0, f1, np.broadcast_to(m, (f1 - f0, FB, 8)))
    return _mask[(x, y)]

base = np.frombuffer(open("out/lo_quartus_0000.rbf", "rb").read(), np.uint8)
def bits(rbf, w):
    f0, f1, m = w
    a = rbf[HDR + f0 * FB: HDR + f1 * FB] & ~base[HDR + f0 * FB: HDR + f1 * FB]
    return np.unpackbits(a.reshape(f1 - f0, FB, 1), axis=2, bitorder="little").astype(bool) & m

P = re.compile(r".*_X(\d+)_Y(\d+)_N\d+_I\d+$")
def is_in(u, v):
    return (v.startswith("M4K_") or v.startswith(("LOCAL_INTERCONNECT_X13_", "LOCAL_INTERCONNECT_X25_"))) \
        and not u.startswith("M4K_BUFFER")

def rbf_path(d):
    _, l, s, r = d["design"].split(":")[:4]
    names = [d["build"] + ".rbf"] if "build" in d else [f"c10_016__rom2-{l}-{s}-{r}__{d['pins']}.rbf"]
    for W in WORK:
        for n in names:
            if os.path.exists(os.path.join(W, n)): return os.path.join(W, n)
    return None

builds = []                                # (site, hops, dsts, rbf)
miss = 0
for f in sorted(g for D in DS for g in glob.glob(D + "/*.route.json")):
    d = json.load(open(f)); rb = rbf_path(d)
    if not rb: miss += 1; continue
    hops, dsts = set(), set()
    for p in d["paths"].values():
        ns = [n[0] for n in p]
        for a, b in zip(ns, ns[1:]):
            dsts.add(b)
            if is_in(a, b): hops.add(f"{a}->{b}")
    s = d["design"].split(":")[2]
    builds.append((s, hops, dsts, np.frombuffer(open(rb, "rb").read(), np.uint8)))
print(len(builds), "builds,", miss, "without .rbf", flush=True)
by_site = collections.defaultdict(list)
for i, b in enumerate(builds): by_site[b[0]].append(i)

use = collections.defaultdict(list)
for i, b in enumerate(builds):
    for h in b[1]: use[h].append(i)

def measure(idx, v, w, site):
    inter = None
    for i in idx:
        c = bits(builds[i][3], w); inter = c if inter is None else inter & c
    und = [i for i in by_site[site] if v not in builds[i][2]][:300]
    und += [i for i in range(len(builds)) if builds[i][0] != site and v not in builds[i][2]][:max(0, 300 - len(und))]
    for i in und:
        if not inter.any(): break
        inter &= ~bits(builds[i][3], w)
    f0 = w[0]
    return sorted((int(f0 + f), int(b), int(p)) for f, b, p in zip(*np.nonzero(inter))), len(und)

res = {}
for n, (h, idx) in enumerate(sorted(use.items())):
    if len(idx) < MIN: continue
    v = h.split("->")[1]; m = P.match(v); x, y = int(m.group(1)), int(m.group(2))
    cells, nu = measure(idx, v, window(x, y), f"X{x}_Y{y}")
    res[h] = {"uses": len(idx), "undriven": nu, "cells": cells}
    if n % 500 == 0: print(n, "/", len(use), flush=True)

rnd = random.Random(106)
cands = sorted(h for h in res if res[h]["uses"] >= 10)
ctl = {}
for h in rnd.sample(cands, min(5, len(cands))):
    v = h.split("->")[1]; m = P.match(v); x, y = int(m.group(1)), int(m.group(2))
    u = set(use[h])                         # the hard case: builds at the same site (block placed, ROM contents in
    pool = [i for i in by_site[f"X{x}_Y{y}"] if i not in u]     # the window) that do not use h
    if len(pool) < 3: continue
    idx = rnd.sample(pool, min(res[h]["uses"], len(pool)))
    cells, nu = measure(idx, v, window(x, y), f"X{x}_Y{y}")
    ctl["CONTROL:" + h] = {"uses": len(idx), "undriven": nu, "cells": cells}
ok = all(not c["cells"] for c in ctl.values())
print(len(res), "input hops measured; control", "PASS (all empty)" if ok else "FAIL",
      [len(c["cells"]) for c in ctl.values()])
c = collections.Counter((min(v["uses"], 10) >= 3, len(v["cells"])) for v in res.values())
print("(>=3 uses, code size):", sorted(c.items())[:20])
json.dump({"hops": res, "control": ctl, "control_pass": ok}, open(OUT, "w"))
