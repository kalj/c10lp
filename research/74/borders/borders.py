#!/usr/bin/env python3
"""#74 research: danielgusvt's border-wire renaming (14sea/Cyclone_CRAM_Mapper#5, 29 Dec 23:09) tested on the 10CL016.
Ordinary homes (the LAB with the driver mux): R4 I0-16 (x-1,y), I17-33 (x+3,y); C4 I0-11 (x,y-1), I12-23 (x,y+4).
Renaming: C4 Y0 I(4k+q) -> I(12+k), home row by (x mod 4, q) per his table; C4 Y1 I48-59 -> I12-23, home row 5;
R4 X0 I(68+4k+q) -> I(17+k), home X3 for q=0 (y mod 4 in 0,1) / q=3 (y mod 4 in 2,3), other q not keyed.
Driver codes keyed by the HOME LAB's x mod 4 / y mod 4, learned from ordinary certified switches (code relative to
the home LAB's anchor), applied to border destinations. Derived facts only; run locally.
   borders.py OUTDIR"""
import gzip, json, os, re, sys, collections
W = "/home/kalle/claude-c10lp-workdir"; sys.path[:0] = [W + "/c10lp-bl2/lib", W + "/c10lp-bl2/mapping", W + "/c10lp-bl2/flow"]
import basegen as B, lutpos
PS = lutpos.PLANE_START; INV = sorted((v, k) for k, v in PS.items())
ANC = {(x, y): (f0, l0) for (x, y), f0, l0 in B.labs()}
OUTD = sys.argv[1] if len(sys.argv) > 1 else "."
RX = re.compile(r"^([A-Z0-9_]+?)_X(\d+)_Y(\d+)_N0_I(\d+)$")
def P(w):
    m = RX.match(w); return (m[1], int(m[2]), int(m[3]), int(m[4])) if m else None
HIS = {0: {1: 2, 0: 3, 3: 4}, 1: {0: 2, 3: 3, 2: 4}, 2: {2: 2, 1: 3, 0: 4}, 3: {3: 2, 2: 3, 1: 4}}   # his EP4CE6 table
OURS = {0: HIS[0], 1: HIS[3], 2: HIS[1], 3: HIS[2]}      # fitted on the 10CL016 corpus (fit_bottom.py): rows reassigned
BOTTOM = OURS if os.environ.get("BORDERS_TABLE", "ours") == "ours" else HIS
def home_ord(t, x, y, i):
    """Ordinary wire -> (home x, home y) or None."""
    if t == "R4": return (x - 1, y) if i <= 16 else (x + 3, y) if i <= 33 else None
    if t == "C4": return (x, y - 1) if i <= 11 else (x, y + 4) if i <= 23 else None
    return None
def rename(w):
    """-> (rule, type, ordinary index, home) ; rule None for an ordinary wire; ('not keyed', ...) per his tables."""
    p = P(w)
    if not p: return None
    t, x, y, i = p
    if t == "C4" and y == 0 and i < 48:
        k, q = divmod(i, 4); h = BOTTOM[x % 4].get(q)
        return ("C4 Y0", t, 12 + k, (x, h)) if h else ("C4 Y0 not keyed", t, 12 + k, None)
    if t == "C4" and y == 1 and 48 <= i <= 59:
        return ("C4 Y1 I48-59", t, i - 36, (x, 5))
    if t == "C4" and y == 1 and i < 48:
        return ("C4 Y1 I0-47 (I/O-driven)", t, i, None)
    if t == "R4" and x == 0 and i >= 68:
        k, q = divmod(i - 68, 4)
        ok = (q == 0 and y % 4 in (0, 1)) or (q == 3 and y % 4 in (2, 3))
        return ("R4 X0", t, 17 + k, (3, y)) if ok else ("R4 X0 not keyed", t, 17 + k, None)
    return (None, t, i, home_ord(t, x, y, i))
def rel(bits, h):
    """Code relative to the home LAB's anchor in row space (lutpos.PLANE_START): (frame offset, row offset)."""
    fa, la = ANC[h]; return tuple(sorted((f - fa, b + PS[q] - la) for f, b, q in bits))
def ab(r, h):
    """Back to (frame, byte, plane). Rows at a plane's end alias the next plane's first bytes; the higher plane is
    taken (the R4 X0 misses are all such rows)."""
    fa, la = ANC[h]; out = []
    for df, dr in r:
        row = dr + la; s, q = max((v, k) for v, k in INV if v <= row); out.append([df + fa, row - s, q])
    return out
def key(u, t, iv, h):
    pu = P(u)
    if not pu: return None
    return (pu[0], pu[3], pu[1] - h[0], pu[2] - h[1], t, iv, h[0] % 4, h[1] % 4)
if __name__ == "__main__":
    tab = json.load(open(W + "/c10lp-bl2/out/strict_switches_goald.json"))
    # learn: ordinary destinations with a home in the LAB grid, ordinary sources
    learn = collections.defaultdict(collections.Counter)
    for pip, bits in tab.items():
        u, v = pip.split("->"); rv = rename(v)
        if not bits or not rv or rv[0] is not None or rv[3] not in ANC or (rename(u) or (None,))[0] is not None: continue
        k = key(u, rv[1], rv[2], rv[3])
        if k: learn[k][rel(bits, rv[3])] += 1
    amb = sum(1 for c in learn.values() if len(c) > 1)
    print(f"learned keys {len(learn)} from ordinary certified switches; keys with more than one code: {amb}")
    # border destinations: every table row (bits0950 export: all modelled switches, any status)
    st = {}
    for l in gzip.open(W + "/own77/bits0950_default.jsonl.gz", "rt"):
        e = json.loads(l); st[e["pip"]] = e["status"]
    for p in tab:
        st.setdefault(p, "certified (master)")
    rows = []
    for pip, s in st.items():
        u, v = pip.split("->"); rv = rename(v)
        if not rv or rv[0] is None: continue
        r = {"pip": pip, "rule": rv[0], "status": s.split("(")[0].strip(), "certified": pip in tab and bool(tab[pip])}
        if rv[3] and rv[3] in ANC and (rename(u) or (None,))[0] is None:
            k = key(u, rv[1], rv[2], rv[3]); c = learn.get(k)
            if c:
                (code, n), = c.most_common(1); r["pred"] = ab(code, rv[3]); r["pred n"] = n; r["pred unique"] = len(c) == 1
                if r["certified"]: r["agree"] = sorted(map(tuple, r["pred"])) == sorted(map(tuple, tab[pip]))
            else: r["pred"] = None
        rows.append(r)
    json.dump(rows, open(os.path.join(OUTD, "border_rows.json"), "w"))
    by = collections.defaultdict(collections.Counter)
    for r in rows:
        c = by[r["rule"]]; c["switches"] += 1; c["certified now"] += r["certified"]
        c["keyed (rule gives a home in the grid)"] += "pred" in r
        c["predicted (a learned code)"] += bool(r.get("pred"))
        if r["certified"] and r.get("pred"): c["certified: prediction agrees"] += r["agree"]; c["certified: prediction differs"] += not r["agree"]
        if not r["certified"] and r.get("pred"): c["not certified, predicted"] += 1
    for k, c in sorted(by.items()): print(k, dict(c))
