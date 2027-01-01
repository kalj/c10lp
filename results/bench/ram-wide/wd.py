#!/usr/bin/env python3
"""rw106-run/wd.py OUT.json (in c10lp-rw106), part 1 of the wide RAMs:
(1) config cells: per size, the block's cells (m9kramports.cells: the band from the block's first frame over its width) outside the contents
array that differ from the 256x9 partner (same position, same seed), in all 6 builds alike (seed-independent) or only in some; each split
into m9kblock's named cells (RAM_NAMED, with its name) and unnamed ones. Cells of a known (pin, line) code of a line either build uses are
left out (routes, not configuration).
(2) contents control: 20 single-bit flips per size at X13_Y9 seed 9200 vs the unflipped build: the whole bitstream's differing bits; the
prediction is exactly one, the array cell m9kpatch.cell(site, w | (256 - D), b, 36x256). Counts; a miss is listed (position only)."""
import os, sys, re, json, glob, collections
C = "/home/kalle/claude-c10lp-workdir/c10lp-rw106"; os.chdir(C); sys.path[:0] = [C + "/lib", C + "/mapping", C + "/flow"]
import m9kblock as B, m9kpatch, m9kramports as MP
P = json.load(open("out/m9kram_ports.json"))["ports"]
SIZES = [(10, 256), (16, 256), (18, 256), (18, 32), (20, 256), (32, 256), (36, 256), (32, 32), (36, 32), (32, 16)]
name = lambda w, d, v, site, seed: glob.glob(f"out/builds/c10_016__ramw{w}x{d}_{v}{site}{seed}_X0Y0N0__vidor.rbf")[0]
NAMES = {}
for k, v in B.WIDTH.items(): NAMES[v] = f"width code {k}"
NAMES[B.NOT_X36] = "NOT_X36"
for m, (a, b) in list(B.MODES.items()) + [("x36 " + m, ab) for m, ab in B.X36_MODES.items()]:
    for c in a: NAMES.setdefault(c, f"mode {m} (set)")
    for c in b: NAMES.setdefault(c, f"mode {m} (clear)")
for c in B.CLK_CELLS: NAMES.setdefault(c, "clock select")


def array(site):
    x, y = B._site(site); f0 = m9kpatch.F[x]; pos = B._positions(y)
    back = {(f - f0, u): None for f in range(f0 + B.FIRST, B.END[x]) for u in pos}
    at = {}
    for f in range(f0 + B.FIRST, B.END[x]):
        for u, (b, p) in pos.items():
            at[(f, b, p)] = (f - f0, u)
    return {at[m9kpatch.cell(site, a, b, B.X36)] for a in range(256) for b in range(36)}


def routecells(p):
    out = set()
    for port, line in MP.uses(p).items():
        if port == "WE":
            out |= {tuple(c) for c in json.load(open("out/m9kram_ports.json"))["write enable"]}
            continue
        k = int(port[1:]); q = port[0] + str(k + 1 if port[0] in "AB" else k)
        if q in P and line in P[q]:
            out |= {tuple(c) for c in P[q][line]}
    return out


res = {"config": {}, "flips": {}}
ARR = {s: array(s) for s in ("X13_Y9", "X25_Y10")}
for w, d in SIZES:
    diffs = []
    for site in ("X13_Y9", "X25_Y10"):
        for seed in (9200, 9201, 9202):
            a, b = name(w, d, "p", site, seed), name(9, 256, "p", site, seed)
            ca, cb = MP.cells(open(a, "rb").read(), site), MP.cells(open(b, "rb").read(), site)
            skip = ARR[site] | routecells(a) | routecells(b)
            diffs.append({("+" if c in ca else "-", c) for c in (ca ^ cb) - skip})
    allb = set.intersection(*diffs); some = set.union(*diffs) - allb
    summ = lambda S: dict(collections.Counter(f"{sg} {NAMES.get(c, 'unnamed')}" for sg, c in S))
    res["config"][f"{w}x{d}"] = {"in all 6 builds": summ(allb), "in some builds only": summ(some), "_cells_local": sorted(map(list, allb))}
    # flips
    base = open(name(w, d, "p", "X13_Y9", 9200), "rb").read()
    cnt = collections.Counter(); miss = []
    for f in sorted(glob.glob(f"out/builds/c10_016__ramw{w}x{d}_f*X13_Y99200_X0Y0N0__vidor.rbf")):
        m = re.search(r"_f(\d+)\.(\d+)X13", f); wa, bb = int(m[1]), int(m[2])
        fl = open(f, "rb").read()
        dif = [i * 8 + j for i in range(len(base)) if base[i] != fl[i] for j in range(8) if (base[i] ^ fl[i]) >> j & 1]
        c = m9kpatch.cell("X13_Y9", wa | (256 - d), bb, B.X36)
        pred = (B.HDR + c[0] * B.FB + c[1]) * 8 + c[2]
        ok = dif == [pred]
        cnt["exactly the predicted cell" if ok else "MISS"] += 1
        if not ok:
            miss.append({"word": wa, "bit": bb, "differing bits": len(dif), "predicted among them": pred in dif})
    res["flips"][f"{w}x{d}"] = {"counts": dict(cnt), "misses": miss}
json.dump(res, open(sys.argv[1], "w"), indent=1)
for k in res["config"]:
    print("==", k, "config all:", res["config"][k]["in all 6 builds"], "some:", res["config"][k]["in some builds only"])
    print("   flips:", res["flips"][k]["counts"], res["flips"][k]["misses"][:3])
