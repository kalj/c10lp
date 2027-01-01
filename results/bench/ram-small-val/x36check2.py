#!/usr/bin/env python3
"""x36check2.py: the offsets x36check.py found unnamed in >= 90 % of a site's D < 512 builds: how often set in the 512-word builds of
the same site (c10lp-ram106 sdpold, c10lp-rn106 sdpn*x512) and in the ROM builds of the 36x256 layout if any; and what
m9kblock / its docs say about frames > 0 (past F[X]).  Counts only."""
import json, re, sys, glob, collections
sys.path[:0] = ["lib", "flow", "mapping"]
import m9kblock as B, m9kpatch
r = json.load(open("../rs106-run/cellcheck/x36check.json"))["narrow builds (D < 512)"]
want = {s: [tuple(x[:2]) for x in l] for s, l in r["unnamed set in >= 90% of the site's builds (unexplained configuration)"].items()}


def on(rb, site, offs):
    x, y = B._site(site); f0 = m9kpatch.F[x]; pos = B._positions(y)
    return {o for o in offs if B.is_set(rb, (f0 + o[0], *pos[o[1]]))}


out = {}
for kind, pat in (("sdpold 9x512", "../c10lp-ram106/out/builds/*__ramp-sdpold-{s}-*.rbf"), ("narrow Dx512", "../c10lp-rn106/out/builds/*__ramp-sdpn?x512-{s}-*.rbf")):
    for s, offs in want.items():
        fs = sorted(glob.glob(pat.format(s=s))); c = collections.Counter()
        for f in fs:
            c.update(on(open(f, "rb").read(), s, offs))
        out.setdefault(kind, {})[s] = {"builds": len(fs), **{str(o): c[o] for o in offs}}
print(json.dumps(out, indent=0))
print("F", {x: m9kpatch.F[x] for x in (13, 25)}, "END", B.END)
