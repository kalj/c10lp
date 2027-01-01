#!/usr/bin/env python3
"""rcells-run/cellcheck.py OUT.json [--control] (Kepler's 1c, Tycho 1 Jan): an independent check of the RAM block's configuration cells, from
Quartus's own files only (no decoder of ours, no file of ours).
For each of the six ready positions and both layouts (512 x 9, stored 18 x 512; and 36 x 256, every depth <= 256 or width > 9), over all
Quartus builds of a dual-old RAM there: the cells of the block's band (m9kramports.cells: the block's first frame over its width, the row band),
less the contents array (all 256 x 36 cells), that are set in EVERY build and those set in NONE. The layout comes from the design's declared
size, not from the bits.
Compared with m9kblock's table for that layout (config(layout, "BUF", "dual old"), what block_cells() writes; named = RAM_NAMED):
  (i)   set in every build, not named by the table
  (ii)  the table sets it, not set in every build
  (iii) the table requires it clear (named, not set), set in some build
Each exception is labelled: part of a known line code (out/m9kram_ports.json, the write enable pair) = a route cell; else unexplained.
--control: the same with (-3, -10) taken out of the table (a scratch copy of the sets, m9kblock unchanged); it must show up under (i) for 36 x 256.
Builds (the .rbf of): ramp sdpold/sdpoldq (c10lp-ram106), sdpold + sdpn{W}x{D} (c10lp-rn106), cst9x512/cst9x32 + sdpn (c10lp-rk106),
sdpw36 + ramw (c10lp-rw106, not the two-read design), romval's quartus_*_forced.rbf of ram-val (c10lp-ram106) and ram-small-val
(c10lp-rs106). Left out: 8x512 and 4x512 (another layout), and every position but the six. Counts go out; the cell lists stay local."""
import os, sys, re, json, glob, collections
import numpy as np
W = "/home/kalle/claude-c10lp-workdir"; C = W + "/c10lp-rw106"; os.chdir(C); sys.path[:0] = [C + "/lib", C + "/mapping", C + "/flow"]
import m9kblock as B, m9kpatch
SITES = ["X13_Y9", "X13_Y10", "X13_Y11", "X25_Y9", "X25_Y10", "X25_Y11"]
L512, L36 = (18, 512), B.X36
CONTROL = "--control" in sys.argv


def builds():
    out = []          # (path, site, layout, source)
    pat = re.compile(r"c10_016__ramp-(sdpold|sdpoldq|sdpw36|cst9x512|cst9x32|sdpn(\d)x(\d+))-(X\d+_Y\d+)-s\d+__vidor\.rbf$")
    for wt in ("c10lp-ram106", "c10lp-rn106", "c10lp-rk106", "c10lp-rw106"):
        for p in glob.glob(f"{W}/{wt}/out/builds/c10_016__ramp-*.rbf"):
            m = pat.search(os.path.basename(p))
            if not m or m[4] not in SITES:
                continue
            mode = m[1]
            if mode.startswith("sdpn"):
                w, d = int(m[2]), int(m[3])
                if d == 512 and w != 9:
                    continue
                lay = L512 if d == 512 else L36
            else:
                lay = L512 if mode in ("sdpold", "sdpoldq", "cst9x512") else L36
            out.append((p, m[4], lay, f"{wt} ramp {mode}"))
        for p in glob.glob(f"{W}/{wt}/out/builds/c10_016__ramw*.rbf"):
            m = re.search(r"ramw(\d+)x(\d+)_(p|f[\d.]+)(X\d+_Y\d+)\d{4}_", os.path.basename(p))
            if m and m[4] in SITES:
                out.append((p, m[4], L36, f"{wt} ramw"))
    R = W + "/c10lp-results/results/bench"
    for wt, fs in (("c10lp-ram106", ["ram-val/ramval_b1.json"]), ("c10lp-rs106", ["ram-small-val/ramsmall_a.json", "ram-small-val/ramsmall_b.json", "ram-small-val/ramsmall_sanity.json"])):
        for f in fs:
            for t, r in json.load(open(f"{R}/{f}")).items():
                p = f"{W}/{wt}/out/quartus_{t}_forced.rbf"
                if os.path.exists(p) and r.get("site") in SITES:
                    words = r.get("words", 512)
                    out.append((p, r["site"], L512 if words == 512 and r.get("width", 9) == 9 else L36, f"{wt} romval {f.split('/')[0]}"))
    return out


def band(site):
    """relative offset -> (absolute byte, bit) of the band, and the contents array's offsets"""
    x, y = B._site(site); f0, pos = m9kpatch.F[x], B._positions(y)
    at = {(f - f0, u): (f, b, p) for f in range(f0 + B.FIRST, B.END[x]) for u, (b, p) in pos.items()}
    back = {c: o for o, c in at.items()}
    array = {back[m9kpatch.cell(site, a, b, B.X36)] for a in range(256) for b in range(36)}
    offs = sorted(o for o in at if o not in array)
    return offs, np.array([B.HDR + at[o][0] * B.FB + at[o][1] for o in offs]), np.array([at[o][2] for o in offs])


ports = json.load(open(f"{W}/c10lp-rw106/out/m9kram_ports.json"))
route = {tuple(c) for p in ports["ports"].values() for cs in p.values() for c in cs} | {tuple(c) for c in ports["write enable"]}
named_all = set(B.RAM_NAMED)
res, local = {}, {}
groups = collections.defaultdict(list)
for p, s, lay, src in builds():
    groups[s, lay].append((p, src))
for (s, lay), bl in sorted(groups.items()):
    offs, byt, bit = band(s)
    allset = np.ones(len(offs), bool); anyset = np.zeros(len(offs), bool)
    for p, src in bl:
        a = np.frombuffer(open(p, "rb").read(), np.uint8)
        v = (a[byt] >> bit) & 1 == 1
        allset &= v; anyset |= v
    always = {offs[i] for i in np.nonzero(allset)[0]}; ever = {offs[i] for i in np.nonzero(anyset)[0]}
    want = set(B.config(lay, "BUF", "dual old"))
    named = set(named_all)
    if CONTROL:
        want.discard((-3, -10)); named.discard((-3, -10))
    i_ = always - named; ii = {c for c in want if c not in always}; iii = {c for c in named - want if c in ever}
    lab = lambda S: dict(collections.Counter("route cell (a known line code)" if c in route else "unexplained" for c in S))
    key = f"{s} {'512x9 (18x512)' if lay == L512 else '36x256'}"
    res[key] = {"builds": len(bl), "sources": dict(collections.Counter(src for _, src in bl)), "band cells (no contents)": len(offs),
                "set in every build": len(always), "set in none": len(offs) - len(ever),
                "(i) always set, not named": lab(i_), "(ii) table sets, not always set": lab(ii), "(iii) table clears, set in some build": lab(iii)}
    local[key] = {"i": sorted(i_), "ii": sorted(ii), "iii": sorted(iii)}
    print(key, json.dumps({k: v for k, v in res[key].items() if k != "sources"}), flush=True)
json.dump({"control (-3,-10) removed": CONTROL, "positions": res}, open(sys.argv[1], "w"), indent=1)
json.dump(local, open(sys.argv[1].replace(".json", "_cells_local.json"), "w"), indent=0)
