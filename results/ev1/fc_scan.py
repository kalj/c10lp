#!/usr/bin/env python3
"""rd270156 (Tycho point 4): per corpus build (161,911, c10lp/out/fuzz_corpus): half (md5 split as c4gen), the hops with
both ends in X16..X18 / Y0..Y2 or touching C4_X17_Y1_N0_I54 / C4_X17_Y0_N0_I27, and the state of a few cells (single-byte
reads).  Output stays on benny (decoded bits).   scan.py OUT.pkl"""
import os, sys, json, re, pickle, hashlib
from concurrent.futures import ProcessPoolExecutor
CORPUS = "/home/kalle/claude-c10lp-workdir/c10lp/out/fuzz_corpus"
CELLS = [(923, 85, 7), (930, 125, 7), (923, 86, 7), (923, 84, 7), (922, 85, 7), (924, 85, 7), (923, 85, 6), (927, 84, 6), (928, 84, 6)]
NODE = re.compile(r"^\w+?_X(\d+)_Y(\d+)_N0_I\d+$")
KEY = ("C4_X17_Y1_N0_I54", "C4_X17_Y0_N0_I27")
def near(n):
    m = NODE.match(n); return bool(m) and 16 <= int(m[1]) <= 18 and int(m[2]) <= 2
def one(nm):
    try: d = json.load(open(os.path.join(CORPUS, nm + ".route.json")))
    except Exception: return None
    hops = set()
    for p in (d.get("paths") or {}).values():
        ns = [n[0] for n in p if isinstance(n, list) and n and isinstance(n[0], str)]
        for a, b in zip(ns, ns[1:]):
            if (near(a) and near(b)) or a in KEY or b in KEY: hops.add(f"{a}->{b}")
    try:
        with open(os.path.join(CORPUS, nm + ".rbf"), "rb") as f:
            bits = []
            for fr, by, pl in CELLS:
                f.seek(32 + fr * 255 + by); bits.append(f.read(1)[0] >> pl & 1)
    except Exception: return None
    return nm, "A" if hashlib.md5(nm.encode()).digest()[0] % 2 == 0 else "B", sorted(hops), bits
if __name__ == "__main__":
    names = sorted(f[:-len(".route.json")] for f in os.listdir(CORPUS) if f.endswith(".route.json"))
    with ProcessPoolExecutor(12) as ex: out = [r for r in ex.map(one, names, chunksize=400) if r]
    pickle.dump({"cells": CELLS, "builds": out}, open(sys.argv[1], "wb")); print(len(out), "builds")
