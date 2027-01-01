#!/usr/bin/env python3
"""rw106-run/we.py OUT.json (in c10lp-rw106): the contents control again, without the frames' CRC bytes (xdev.cells): 20 single-bit flips per
size at X13_Y9 seed 9200 against the unflipped build. Prediction: exactly one differing bit, m9kpatch.cell(site, w | (256 - D), b, 36x256).
wd.py's first pass counted whole-bitstream bits, CRC bytes included (8-26 per flip)."""
import os, sys, re, json, glob, collections
C = "/home/kalle/claude-c10lp-workdir/c10lp-rw106"; os.chdir(C); sys.path[:0] = [C + "/lib", C + "/mapping", C + "/flow"]
import m9kblock as B, m9kpatch, xdev, rbfgeom
SIZES = [(9, 256), (10, 256), (16, 256), (18, 256), (18, 32), (20, 256), (32, 256), (36, 256), (32, 32), (36, 32), (32, 16)]
res = {}
for w, d in SIZES[1:]:
    base = open(glob.glob(f"out/builds/c10_016__ramw{w}x{d}_pX13_Y99200_X0Y0N0__vidor.rbf")[0], "rb").read()
    g = rbfgeom.infer(base)
    assert g.preamble == B.HDR and g.frame == B.FB, (g.preamble, g.frame)
    cnt = collections.Counter(); miss = []; bits = set()
    for f in sorted(glob.glob(f"out/builds/c10_016__ramw{w}x{d}_f*X13_Y99200_X0Y0N0__vidor.rbf")):
        m = re.search(r"_f(\d+)\.(\d+)X13", f); wa, bb = int(m[1]), int(m[2]); bits.add(bb)
        dif = sorted(xdev.cells(base, open(f, "rb").read(), g))
        pred = m9kpatch.cell("X13_Y9", wa | (256 - d), bb, B.X36)
        ok = dif == [tuple(pred)]
        cnt["exactly the predicted cell" if ok else "MISS"] += 1
        if not ok:
            miss.append({"word": wa, "bit": bb, "differing": len(dif), "predicted among them": tuple(pred) in dif})
    res[f"{w}x{d}"] = {"counts": dict(cnt), "bits covered": len(bits), "bits >= 9": sum(b >= 9 for b in bits), "misses": miss}
    print(f"{w}x{d}", res[f"{w}x{d}"])
json.dump(res, open(sys.argv[1], "w"), indent=1)
