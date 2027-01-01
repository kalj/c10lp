"""mv106-run/blocks.py (multi-val extra check, Tycho 1 Jan): for certified designs, the M9K blocks Quartus's forced build uses
(m9kblock.read(..., ram=True) over the 56 sites) against the record's "memories" (count, and each block's layout / mode).
usage: blocks.py RES.json [N]   -> prints per design and a summary; reads out/quartus_<d>_forced.rbf and out/ypnr_<d>.rbf"""
import json, sys, random, collections
sys.path[:0] = ["lib", "mapping", "flow"]
import m9kblock as B
SITES = [f"X{x}_Y{y}" for x in (13, 25) for y in range(1, 29)]
res = json.load(open(sys.argv[1])); n = int(sys.argv[2]) if len(sys.argv) > 2 else 30
cert = sorted(k for k, v in res.items() if v.get("certified"))
pick = sorted(random.Random("mv106:blocks:" + sys.argv[1]).sample(cert, min(n, len(cert))))
t = collections.Counter()
for d in pick:
    r = res[d]; mem = r.get("memories") or []
    row = {}
    for kind in ("quartus", "ypnr"):
        f = f"out/quartus_{d}_forced.rbf" if kind == "quartus" else f"out/ypnr_{d}.rbf"
        rbf = open(f, "rb").read(); used = []
        for s in SITES:
            b = B.read(rbf, s, ram=True)
            if b["used"]: used.append((s, b["layout"], b["mode"], len(b["problems"])))
        row[kind] = used
    q, y = row["quartus"], row["ypnr"]
    same = [(a[0], a[1], a[2]) for a in q] == [(a[0], a[1], a[2]) for a in y]
    ok = len(q) == len(mem)
    t["count = memories" if ok else "COUNT DIFFERS"] += 1; t["quartus = ypnr blocks" if same else "BLOCKS DIFFER"] += 1
    print(d, "memories", len(mem), [m[2] for m in mem], "| quartus", [(s, f"{l[0]}x{l[1]}" if l else None, m, p) for s, l, m, p in q], "| ypnr same" if same else f"| ypnr {y}", flush=True)
print(dict(t))
