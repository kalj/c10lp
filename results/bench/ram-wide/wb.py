#!/usr/bin/env python3
"""rw106-run/wb.py (in c10lp-rw106): (1) contents: m9kblock.read's 36x256 words against the logical memory (xdev.rom_words("r7", W, D)):
hypothesis word w bit b -> layout address w, column b, all else 0; (2) the last route node into each data / address / write-enable port per
logical index (pattern with the position and bit replaced), so which pin carries logical bit k."""
import os, sys, re, json, glob, collections
C = "/home/kalle/claude-c10lp-workdir/c10lp-rw106"; os.chdir(C); sys.path[:0] = [C + "/lib"]
import m9kblock as B, xdev
BD = C + "/out/builds/"
SIZES = [(9, 256), (10, 256), (16, 256), (18, 256), (18, 32), (20, 256), (32, 256), (36, 256), (32, 32), (36, 32), (32, 16)]
out = {}
for w, d in SIZES:
    logical = xdev.rom_words("r7", w, d)
    cont = collections.Counter(); pins = collections.defaultdict(collections.Counter)
    for site in ("X13_Y9", "X25_Y10"):
        for seed in (9200, 9201, 9202):
            p = glob.glob(BD + f"c10_016__ramw{w}x{d}_p{site}{seed}_X0Y0N0__vidor.rbf")[0]
            r = B.read(open(p, "rb").read(), site, ram=True)
            ws = r["words"]
            ok = all(ws[a] == logical[a] for a in range(d)) and not any(ws[d:])
            cont["word w bit b at address w column b, rest 0" if ok else "DIFFERENT"] += 1
            if not ok:
                L = logical + [0] * (256 - d); bad = [(a, hex(ws[a]), hex(L[a])) for a in range(256) if ws[a] != L[a]]
                cont[f"first differences {bad[:3]} ({len(bad)} words)"] += 1
            nets = json.load(open(p[:-4] + ".rcfroutes.json"))["nets"]
            for sig, bl in nets.items():
                for x in bl:
                    dp = x["dest"][1] or ""
                    if not dp.startswith("PORT") or not x["path"]:
                        continue
                    if dp.startswith("PORTADATAIN"):
                        key = "D" + re.search(r"\[(\d+)\]$", x["dest"][0])[1]
                    else:
                        key = dp
                    last = re.sub(r"_X\d+_Y\d+_", "_(site)_", x["path"][-1])
                    pins[key][last + ("" if sig.startswith(("d[", "w[", "a[", "we")) else f" net {sig}")] += 1
    out[f"{w}x{d}"] = {"contents": dict(cont), "pins": {k: dict(v) for k, v in sorted(pins.items(), key=lambda kv: (kv[0][0], int(re.sub(r'\D', '', kv[0]) or 0)))}}
json.dump(out, open(sys.argv[1], "w"), indent=1)
for k, v in out.items():
    print("==", k, v["contents"])
    print("   ", "; ".join(f"{p}: {' | '.join(f'{n} x{c}' for n, c in v2.items())}" for p, v2 in v["pins"].items())[:3000])
