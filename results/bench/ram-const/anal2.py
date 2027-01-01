#!/usr/bin/env python3
"""rk106-run/anal2.py: per (size, site, pin k, tied value): the band cells (outside the contents array) that differ from the partner
in EVERY one of the 6 builds (3 seeds x 2 contents); a cell that differs whatever the seed is a candidate configuration cell of the
tied pin (route cells follow the seed's route).  Then: is each such cell set / clear in the tied build, and is it one the partner's own
route to pin k explains (set in the partner and in the 0-tied builds' partner... ) -- counts only on stdout; cells to a local file."""
import sys, json, collections
sys.argv = ["x", "/dev/null"]
exec(open("/home/kalle/claude-c10lp-workdir/rk106-run/anal.py").read().split("res = collections")[0])
loc = {}; summ = collections.Counter()
for size in ("9x512", "9x32"):
    for site in ("X13_Y9", "X25_Y10"):
        Ps = {s: read(f"sdpn{size}", site, s) for s in (9100, 9101, 9102)}
        A = array(site, Ps[9100]["layout"])
        for k in (0, 2, 3, 8):
            for v in (0, 1):
                inter, n, sets = None, 0, collections.Counter()
                for s in (9100, 9101, 9102):
                    for cm in ("n", "f"):
                        X = read(f"cst{size}_k{k}c{v}_{cm}", site, s)
                        R = Ps[s] if cm == "n" else read(f"cst{size}_k{k}r{v}_{cm}", site, s)
                        dcells = (X["band"] ^ R["band"]) - A
                        inter = dcells if inter is None else inter & dcells; n += 1
                        for c in dcells: sets[(c, c in X["band"])] += 1
                key = f"{size} {site} D{k} tied {v}"
                loc[key] = sorted([list(c) + ["set when tied" if (c, True) in sets else "clear when tied"] for c in inter])
                summ[(size, f"tied {v}", len(inter))] += 1
                print(key, "cells differing from the partner in all 6 builds:", len(inter),
                      "set when tied:", sum(sets[(c, True)] == 6 for c in inter), "clear when tied:", sum(sets[(c, False)] == 6 for c in inter), flush=True)
json.dump(loc, open("/home/kalle/claude-c10lp-workdir/rk106-run/anal2_local_cells.json", "w"), indent=0)
