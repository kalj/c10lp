#!/usr/bin/env python3
"""rs106-run/cellcheck/x36check.py OUT.json: Tycho 1 Jan 08:55: on the worker's narrow builds with D < 512 (c10lp-rn106/out/builds
__ramp-sdpn*; the 36x256 layout), lib/m9kblock.py at 81493d5 (c10lp-rs106): (1) is (-3, -10) set in every one, and in none of the 512-word
builds (c10lp-ram106 sdpold, c10lp-rn106 sdpn 9x512); (2) read(ram=True): layout, mode, problems; (3) every set band cell that is neither
contents nor named (RAM_NAMED), by how many builds of its site have it: a cell set in >= 90 % of a site's builds is configuration that
X36_MODES["dual old"] does not explain; one set in few is a route's.  Counts and offsets only (offsets, not bits, as m9kblock names them)."""
import json, os, re, sys, glob, collections
OUTF = os.path.abspath(sys.argv[1])
RS = "/home/kalle/claude-c10lp-workdir/c10lp-rs106"; RN = "/home/kalle/claude-c10lp-workdir/c10lp-rn106"
RB = "/home/kalle/claude-c10lp-workdir/c10lp-ram106/out/builds"
sys.path[:0] = [RS + "/lib", RS + "/flow", RS + "/mapping"]
import m9kblock as B, m9kpatch
SITES = ["X13_Y9", "X13_Y10", "X13_Y11", "X25_Y9", "X25_Y10", "X25_Y11"]
C = (-3, -10)


def band(rb, site):
    x, y = B._site(site); f0 = m9kpatch.F[x]
    return {(f - f0, u) for f in range(f0 + B.FIRST, B.END[x]) for u, (b, p) in B._positions(y).items() if B.is_set(rb, (f, b, p))}


def arr(site):                                  # the 256 x 36 array's offsets, as read() computes them
    x, y = B._site(site); f0 = m9kpatch.F[x]; pos = B._positions(y)
    back = {(f, b, p): (f - f0, u) for f in range(f0 + B.FIRST, B.END[x]) for u, (b, p) in pos.items()}
    return {back[m9kpatch.cell(site, a, b, B.X36)] for a in range(256) for b in range(36)}


res = {"narrow builds (D < 512)": {}, "512-word builds": {}}
small = [f for f in sorted(glob.glob(RN + "/out/builds/*__ramp-sdpn*.rbf"))]
A = {s: arr(s) for s in SITES}
per = collections.Counter(); c_on = collections.Counter(); lay = collections.Counter(); modes = collections.Counter(); probs = collections.Counter()
unn = collections.defaultdict(collections.Counter); nsite = collections.Counter(); sizes = collections.Counter()
for f in small:
    m = re.search(r"__ramp-sdpn(\d+)x(\d+)-(X\d+_Y\d+)-s(\d+)__", f)
    if not m or int(m[2]) >= 512 or m[3] not in SITES:
        continue
    site = m[3]; rb = open(f, "rb").read(); on = band(rb, site)
    per["builds"] += 1; nsite[site] += 1; sizes[f"{m[1]}x{m[2]}"] += 1
    c_on[C in on] += 1
    r = B.read(rb, site, ram=True)
    lay[str(r["layout"])] += 1; modes[str(r["mode"])] += 1
    for p in r["problems"]:
        probs[re.sub(r"\[.*", "", p) if "without a name" in p else p] += 1
    for o in on - A[site] - B.RAM_NAMED:
        unn[site][o] += 1
res["narrow builds (D < 512)"] = {
    "builds": per["builds"], "per site": dict(nsite), "sizes": dict(sorted(sizes.items())),
    "(-3, -10) set": c_on[True], "(-3, -10) clear": c_on[False],
    "read(ram=True) layout": dict(lay), "mode": dict(modes), "problems (texts without cell lists)": dict(probs.most_common()),
    "unnamed set cells, not contents: distinct offsets per site": {s: len(c) for s, c in sorted(unn.items())},
    "unnamed set in >= 90% of the site's builds (unexplained configuration)": {
        s: sorted([list(o) + [n] for o, n in c.items() if n >= 0.9 * nsite[s]]) for s, c in sorted(unn.items())},
    "unnamed: builds per offset, max over offsets, per site": {s: max(c.values()) if c else 0 for s, c in sorted(unn.items())},
    "unnamed: offsets set in >= 50% of a site's builds": {s: sum(n >= 0.5 * nsite[s] for n in c.values()) for s, c in sorted(unn.items())}}
big = collections.Counter()
for f in sorted(glob.glob(RB + "/*__ramp-sdpold-*.rbf")) + sorted(glob.glob(RN + "/out/builds/*__ramp-sdpn9x512-*.rbf")):
    m = re.search(r"-(X\d+_Y\d+)-s\d+__", f)
    if not m or m[1] not in SITES:
        continue
    big["builds"] += 1; big["(-3, -10) set" if C in band(open(f, "rb").read(), m[1]) else "(-3, -10) clear"] += 1
res["512-word builds"] = dict(big)
json.dump(res, open(OUTF, "w"), indent=1)
print(json.dumps(res, indent=1))
