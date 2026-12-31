#!/usr/bin/env python3
"""LE_BUFFER -> C4 osel step (Tycho 31 Dec, after mapping/oselcheck.py f20b367): the source LE's own output-select cells
(osel / osel2, data/le_output_select.json, frames from lutpos.le_base; the same function as oselcheck.own) are set by our
assembler, so they are not part of the switch's code.  For tag T: codes_{T}o_X*.json = the LE_BUFFER hops of
codes_{T}_X*.json with those cells taken out of the code and of the half-A far cells; "osel removed" lists them.
Control: a removed cell must not be an osel cell of any OTHER LE of the same LAB (else the hop is dropped and counted).
  oselstrip.py T [--full]      (--full: tag Tp with every hop of T, osel taken out of the LE_BUFFER hops only)"""
import sys, os, json, glob, collections, re
W = "/home/kalle/claude-c10lp-workdir"; D = W + "/edgec4"; T = sys.argv[1]
FULL = "--full" in sys.argv; NEW = T + ("p" if FULL else "o")
os.chdir(W + "/c10lp-cs1"); sys.path[:0] = ["lib", "flow", "mapping", "nextpnr"]
import lutpos
osel = json.load(open("data/le_output_select.json"))
def own(x, y, n):                                    # = oselcheck.own (f20b367)
    g0, glo, gbit = lutpos.le_base(lutpos._predict_phys(x, y, n)); odd = (n // 2) % 2
    out = {}
    for w, fr in osel["frames"].items(): out[(g0 + fr, glo + odd, gbit)] = "osel " + w
    for b in (0, 1): out.setdefault((g0 + 8, glo + (odd ^ b), gbit), "osel2")
    return out
c = collections.Counter()
for f in sorted(glob.glob(D + f"/codes/codes_{T}_X*.json")):
    d = json.load(open(f)); o = {}
    for h, v in d.items():
        m = re.match(r"LE_BUFFER_X(\d+)_Y(\d+)_N0_I(\d+)->C4", h)
        if not m:
            if FULL: o[h] = v                         # (--full) every other hop unchanged, so samples and inputs stay as in the run
            continue
        x, y, b = map(int, m.groups()); n = (b // 2) * 2
        try:
            mine = own(x, y, n); others = {}
            for k in range(0, 32, 2):
                if k != n: others.update(own(x, y, k))
        except (KeyError, ValueError): c["no LE position (kept as is)"] += 1; o[h] = dict(v, **{"osel removed": None}); continue
        cells = [tuple(q) for q in v["cells"]]; far = [tuple(q) for q in v.get("far cells") or []]
        rem = [q for q in cells + far if q in mine]
        if any(q in others for q in rem): c["control: a removed cell is another LE's osel cell (hop dropped)"] += 1; continue
        e = dict(v); e["cells"] = [list(q) for q in cells if q not in mine]; e["far cells"] = [list(q) for q in far if q not in mine]
        e["osel removed"] = [[list(q), mine[q]] for q in rem]; e["osel cells of the source LE"] = [[list(q), w] for q, w in mine.items()]
        o[h] = e; c["hops"] += 1; c["with osel removed"] += bool(rem); c["code cells removed"] += sum(q in mine for q in cells); c["far cells removed"] += sum(q in mine for q in far)
    json.dump(o, open(f.replace(f"codes_{T}_X", f"codes_{NEW}_X"), "w"))
print(T, dict(c))
