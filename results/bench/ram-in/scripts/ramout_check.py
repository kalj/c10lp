#!/usr/bin/env python3
"""ram106-run/ramout_check.py (Tycho 1 Jan): two checks on the RAM output codes (M4K_BUFFER I18..I26), for the windows taken
from the ROM's codes.   ramout_check.py CODES_OWN.json OUT.json
1. mux block (entryedge.off_block's rule): all inputs of an R4 / C4 / local-line mux sit in one block of 4 frames x 2 rows
   (row-space index = byte + PLANE_START[plane]).  The block is given by the ROM entry's measured codes into the SAME wire
   (m9kh-run/m9k_codes_out_own.json.gz, other sources); with fewer than 2 there, also the same wire (kind, row, track) at the
   other block column, frames shifted by the column offset (m9kpatch.F: 517 / 1185).  fail = the RAM code does not fit the
   block the others fit; "no block" = no ROM input, or the others don't fit one block themselves.
2. other source: where the ROM entry has another source into the very same wire, its code must differ from the RAM code.
Codes checked: 2-cell codes with >= 10 uses.  Anything that fails or has no block is listed and left out."""
import json, gzip, sys, re, collections
sys.path.insert(0, "/home/kalle/claude-c10lp-workdir/c10lp-ram106/lib")
from lutpos import PLANE_START
F = {13: 517, 25: 1185}
ROM = json.load(gzip.open("/home/kalle/claude-c10lp-workdir/m9kh-run/m9k_codes_out_own.json.gz", "rt"))
into = collections.defaultdict(dict)
for h, v in ROM.items():
    if v["cells"]: into[h.split("->")[1]][h] = [tuple(c[:3]) for c in v["cells"]]
C = json.load(open(sys.argv[1]))
WIRE = re.compile(r"(\w+?)_X(\d+)_Y(\d+)_N0_I(\d+)$")
def rs(cs): return {(f, i + PLANE_START[p]) for f, i, p in cs}
def box(s): return (min(x[0] for x in s), max(x[0] for x in s), min(x[1] for x in s), max(x[1] for x in s))
def fits(b): return b[1] - b[0] <= 3 and b[3] - b[2] <= 1
res, cnt = {}, collections.Counter()
for h, v in sorted(C.items()):
    if v["uses"] < 10 or len(v["cells"]) != 2: continue
    src, d = h.split("->"); code = [tuple(c[:3]) for c in v["cells"]]; xb = int(re.search(r"_X(\d+)_", src)[1])
    others = {u: c for u, c in into.get(d, {}).items() if u != h}
    r = {"check 2 (ROM sources into the same wire)": {u: ("same code" if sorted(c) == sorted(code) else "differs") for u, c in others.items()}}
    blk = [rs(c) for c in others.values()]; how = "ROM codes into the same wire"
    if len(blk) < 2:
        m = WIRE.match(d); k, x, y, i = m[1], int(m[2]), int(m[3]), int(m[4]); xo = 25 if xb == 13 else 13
        d2 = f"{k}_X{x + xo - xb}_Y{y}_N0_I{i}"; sh = F[xb] - F[xo]
        blk += [rs([(f + sh, b, p) for f, b, p in c]) for c in into.get(d2, {}).values()]; how += f" + {d2} (frames {sh:+d})"
    r["block from"] = how; r["block inputs"] = len(blk)
    if len(blk) < 1: c1 = "no block (no ROM input into this wire or its other-column twin)"
    elif not fits(box(set().union(*blk))): c1 = "no block (the other inputs don't fit one block)"
    else: c1 = "pass" if fits(box(set().union(*blk, rs(code)))) else "fail: a cell outside the mux block"
    c2 = "fail: same code as another source" if "same code" in r["check 2 (ROM sources into the same wire)"].values() else "pass" if others else "no other source"
    r["check 1"] = c1; r["check 2"] = c2; r["ok"] = c1 == "pass" and c2 != "fail: same code as another source"
    res[h] = r; cnt[(c1.split(" (")[0], c2)] += 1
print({f"{a} | {b}": n for (a, b), n in sorted(cnt.items())}); print("ok", sum(r["ok"] for r in res.values()), "of", len(res))
json.dump({"_what": __doc__, "hops": res}, open(sys.argv[2], "w"), indent=0)
