#!/usr/bin/env python3
"""chainlen.py DIR... : longest carry chain per design from npnr_<rd>.json (pre-place netlist).
A link = a cell's COUT bit feeding another cell's CIN (or I[2]/I[3], per the coordinator's rule). Output: JSON {rd: longest}."""
import json, sys, glob, os, re
out = {}
for d in sys.argv[1:]:
    for f in glob.glob(os.path.join(d, "npnr_rd*.json")):
        m = re.fullmatch(r"npnr_(rd\d+)\.json", os.path.basename(f))
        if not m: continue
        mods = json.load(open(f))["modules"]; cells = next(iter(mods.values()))["cells"]
        drv = {}; nxt = {}
        for k, c in cells.items():
            b = c.get("connections", {}).get("COUT")
            if b: drv[b[0]] = k
        for k, c in cells.items():
            con = c.get("connections", {})
            for p in ("CIN", "I[2]", "I[3]"):
                b = con.get(p)
                if b and isinstance(b[0], int) and b[0] in drv and drv[b[0]] != k:
                    nxt[drv[b[0]]] = k; break
        has_in = set(nxt.values()); best = 0
        for s in drv.values():
            if s in has_in: continue
            n, c, seen = 1, s, {s}
            while c in nxt and nxt[c] not in seen: c = nxt[c]; seen.add(c); n += 1
            best = max(best, n)
        out[m.group(1)] = best
json.dump(out, sys.stdout, sort_keys=True); print()
