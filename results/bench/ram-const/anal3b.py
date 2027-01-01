#!/usr/bin/env python3
"""rk106-run/anal3.py: the tied-0 cells anal2.py found in all 6 builds of a (size, site, pin): the ~GND route's last node in those builds,
and over ALL 312 builds at that site: for every route (any net, any data pin) ending on that same node vs not, is the cell set.
A cell set exactly when some route ends on that node is that node's route cell, not the constant's."""
import sys, json, glob, re, collections
sys.argv = ["x", "/dev/null"]
exec(open("/home/kalle/claude-c10lp-workdir/rk106-run/anal.py").read().split("res = collections")[0])
loc = json.load(open("/home/kalle/claude-c10lp-workdir/rk106-run/anal2_local_cells.json"))
allb = collections.defaultdict(list)
for p in sorted(glob.glob(BD + "c10_016__ramp-*.rcfroutes.json")):
    m = re.search(r"__ramp-(\S+?)-(X\d+_Y\d+)-s(\d+)__", p); allb[m[2]].append((m[1], int(m[3])))
cache = {}
def R(des, site, seed):
    k = (des, site, seed)
    if k not in cache: cache[k] = read(des, site, seed)
    return cache[k]
for key, cells in loc.items():
    if not cells: continue
    size, site, pin, _, v = key.split()
    if v != "0": continue
    k = int(pin[1:])
    lasts = collections.Counter()
    for s in (9100, 9101, 9102):
        for cm in "nf":
            X = R(f"cst{size}_k{k}c0_{cm}", site, s); lasts[X["drv"][k][2]] += 1
    for c in cells:
        off = tuple(c[:2]); t = collections.Counter()
        for des, s in allb[site]:
            X = R(des, site, s)
            ends = {(d[2], kk) for kk, d in X["drv"].items() if d}
            on = any((l, k) in ends for l in lasts)
            t[("a route to this pin ends on that node" if on else "no route ends there", "cell set" if off in X["band"] else "cell clear")] += 1
        print(key, "GND route last nodes:", dict(lasts), "| cell", "(local)", dict(t), flush=True)
