#!/usr/bin/env python3
"""m9kport: raw bits (beyond the baseline lo_quartus_0000) of every measurement build (m9k-read all2.pkl order) in the
address-mux region, offsets (frame - F[X], unrolled - row origin) frames -16..-4 and 254..263, rows -40..0, read with
m9kblock.cell - NOT m9k-read's "unnamed" list, which leaves out frames below -11 and cells the reader names (31 Dec: the
16 apparent disagreements with the old port model).   rawreg.py OUT.pkl [workers]"""
import sys, os, json, pickle
from concurrent.futures import ProcessPoolExecutor
sys.path.insert(0, "/home/kalle/claude-c10lp-workdir/m9kread"); os.environ["C10LP_GOALD"] = "1"
_argv = sys.argv; sys.argv = ["x"]; import read1; sys.argv = _argv
M = read1.M
OFF = [(f, r) for f in [*range(-16, -3), *range(254, 264)] for r in range(-40, 1)]
BASE = open("/home/kalle/claude-c10lp-workdir/c10lp-brepl/out/lo_quartus_0000.rbf", "rb").read()
CELLS = {}
def cells(site):
    if site not in CELLS: CELLS[site] = [(o, M.cell(site, o)) for o in OFF]
    return CELLS[site]
def one(r):
    for d, wk in read1.SRC:
        p = os.path.join(d, r["f"])
        if os.path.exists(p): break
    rec = json.load(open(p)); rb = read1.rbf_of(p, wk, rec); b = open(rb, "rb").read()
    on = set()
    for o, c in cells(r["site"]):
        if c is None: continue
        i = 32 + c[0] * 255 + c[1]
        if (b[i] >> c[2]) & 1 and not (BASE[i] >> c[2]) & 1: on.add(o)
    return on
if __name__ == "__main__":
    os.chdir("/home/kalle/claude-c10lp-workdir/c10lp-m9kread")
    o = pickle.load(open("/home/kalle/claude-c10lp-workdir/m9kread/all2.pkl", "rb"))
    with ProcessPoolExecutor(int(sys.argv[2]) if len(sys.argv) > 2 else 8) as ex: out = list(ex.map(one, o, chunksize=100))
    pickle.dump(out, open(sys.argv[1], "wb")); print(len(out), sum(map(len, out)) / len(out))
