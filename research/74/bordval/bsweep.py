#!/usr/bin/env python3
"""Corpus sweep (the release gate's pass: every code bit set in every Quartus corpus use, >= 3 uses; sweep2.py's
reading: raw .rbf bits, uses = consecutive nodes of a .route.json path) over the border group's predicted codes,
the proven controls (master codes) and the seeded wrong codes. Local: only counts and PIP names leave benny."""
import json, os, sys, collections
from multiprocessing import Pool
W = "/home/kalle/claude-c10lp-workdir"; CORPUS = W + "/c10lp/out/fuzz_corpus"
GRP = {p: [tuple(b) for b in c] for p, c in json.load(open("group_codes.json")).items()}
SEED = {p: [tuple(b) for b in c] for p, c in json.load(open("seeded.json")).items()}
TAB = json.load(open(W + "/c10lp-bl2/out/strict_switches_goald.json"))
PROVEN = {p: [tuple(b) for b in TAB[p]] for p in json.load(open(W + "/r3-303-run/proven_before303.json")) if TAB.get(p)}
CODES = collections.defaultdict(list)                 # real pip -> [(key, code)]
for d in (GRP, PROVEN, SEED):
    for k, c in d.items(): CODES[k.split("#")[0]].append((k, c))
def work(names):
    acc = {}
    for nm in names:
        try:
            rj = json.load(open(os.path.join(CORPUS, nm + ".route.json"))); rbf = open(os.path.join(CORPUS, nm + ".rbf"), "rb").read()
        except (OSError, ValueError): continue
        used = set()
        for pth in rj.get("paths", {}).values():
            ns = [x[0] for x in pth if isinstance(x, list) and x and isinstance(x[0], str)]
            used |= {f"{a}->{b}" for a, b in zip(ns, ns[1:])}
        for p in used & CODES.keys():
            for key, c in CODES[p]:
                a = acc.setdefault(key, [0, 0])
                a[0] += 1; a[1] += all(rbf[32 + f * 255 + b] >> q & 1 for f, b, q in c)
    return acc
if __name__ == "__main__":
    names = sorted(e.name[:-11] for e in os.scandir(CORPUS) if e.name.endswith(".route.json"))
    tot = collections.defaultdict(lambda: [0, 0])
    with Pool(int(sys.argv[1]) if len(sys.argv) > 1 else 8) as pool:
        for acc in pool.imap_unordered(work, [names[i::128] for i in range(128)]):
            for k, (u, s) in acc.items(): tot[k][0] += u; tot[k][1] += s
    def v(k):
        u, s = tot.get(k, (0, 0))
        return "unused" if u == 0 else "flag" if s < u else "pass" if u >= 3 else "pass, < 3 uses"
    per = {k: v(k) for k in list(GRP) + list(PROVEN) + list(SEED)}
    json.dump({"builds": len(names), "verdict": per, "uses": {k: tot[k] for k in per if k in tot}}, open("sweep_out.json", "w"))
    print(len(names), "builds")
    for name, ks in (("group", GRP), ("control: proven", PROVEN), ("control: seeded his-home", [k for k in SEED if "hishome" in k]),
                     ("control: seeded frame-shift", [k for k in SEED if "frame" in k])):
        print(name, len(ks), dict(collections.Counter(per[k] for k in ks)))
