#!/usr/bin/env python3
"""rw106-run/wc.py OUT.json (in c10lp-rw106): which physical input pin carries each logical port of the wide RAMs, by the known line codes
(out/m9kram_ports.json: the two cells of (pin, line), learned on 512x9 builds; A0-A8, B0-B8, D0-D8). Per use (logical port as Quartus
names it: PORTAADDR[k] -> "A k", PORTBADDR[k] -> "B k", data atom q_b[k] -> "D k"; its line from the RCF) the pins whose code for that line
reads set in the build. Counts only."""
import os, sys, re, json, glob, collections
C = "/home/kalle/claude-c10lp-workdir/c10lp-rw106"; os.chdir(C); sys.path[:0] = [C + "/lib", C + "/mapping", C + "/flow"]
import m9kramports as MP
P = json.load(open("out/m9kram_ports.json"))["ports"]
SIZES = [(9, 256), (10, 256), (16, 256), (18, 256), (18, 32), (20, 256), (32, 256), (36, 256), (32, 32), (36, 32), (32, 16)]
res = {}
for w, d in SIZES:
    agg = collections.defaultdict(collections.Counter)
    for site in ("X13_Y9", "X25_Y10"):
        for seed in (9200, 9201, 9202):
            p = glob.glob(f"out/builds/c10_016__ramw{w}x{d}_p{site}{seed}_X0Y0N0__vidor.rbf")[0]
            on = MP.cells(open(p, "rb").read(), site)
            for port, line in MP.uses(p).items():
                if port == "WE":
                    continue
                hit = sorted(pin for pin, codes in P.items() if pin[0] == port[0] and line in codes and all(tuple(c) in on for c in codes[line]))
                agg[port][" ".join(hit) if hit else ("no code for this line" if not any(line in c for pin, c in P.items() if pin[0] == port[0]) else "none set")] += 1
    res[f"{w}x{d}"] = {k: dict(v) for k, v in sorted(agg.items(), key=lambda kv: (kv[0][0], int(kv[0][1:])))}
json.dump(res, open(sys.argv[1], "w"), indent=1)
for k, v in res.items():
    print("==", k); print("  ", "; ".join(f"{p}->{dict(c)}" for p, c in v.items()))
