#!/usr/bin/env python3
"""rk106-run/anal5.py: logic elements (fitter: Total logic elements, combinational with no register) of each tied build minus its partner."""
import re, glob, collections
BD = "/home/kalle/claude-c10lp-workdir/c10lp-rk106/out/builds/"
def le(p):
    t = open(p, errors="replace").read()
    return int(re.search(r"^; Total logic elements\s*;\s*([\d,]+)", t, re.M)[1].replace(",", "")), int(re.search(r"Combinational with no register\s*;\s*(\d+)", t)[1])
c = collections.Counter()
for p in sorted(glob.glob(BD + "c10_016__ramp-cst*.fit.rpt")):
    m = re.search(r"ramp-cst(\d+x\d+)_(\w+?)_([nf])-(X\d+_Y\d+)-s(\d+)__", p)
    size, pins, cm, site, seed = m.groups()
    if "r" in pins:
        continue
    ref = BD + (f"c10_016__ramp-sdpn{size}-{site}-s{seed}__vidor.fit.rpt" if cm == "n" else
                f"c10_016__ramp-cst{size}_{pins.replace('c', 'r')}_{cm}-{site}-s{seed}__vidor.fit.rpt")
    a, b = le(p), le(ref)
    kind = "two pins (0 and 1)" if pins.count("k") == 2 else f"tied {pins[-1]}"
    c[(kind, f"LEs {a[0] - b[0]:+d}", f"comb-only {a[1] - b[1]:+d}")] += 1
for k, v in sorted(c.items()): print(k, v)
