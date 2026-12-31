import json, os, collections, re
from multiprocessing import Pool
C = "/home/kalle/claude-c10lp-workdir/c10lp/out/fuzz_corpus"; V = "C4_X3_Y1_N0_I20"
def work(names):
    c = collections.Counter()
    for nm in names:
        try: rj = json.load(open(f"{C}/{nm}.route.json"))
        except (OSError, ValueError): continue
        g = None
        for net, pth in rj.get("paths", {}).items():
            ns = [x[0] for x in pth if isinstance(x, list) and x and isinstance(x[0], str)]
            if V in ns: g = "G1" if ns.index(V) else (g or "G2")
        if g:
            c[(g, "PIN in name" if "PIN" in nm.upper() else re.match(r"c10_016__([a-z]+)", nm).group(1) if re.match(r"c10_016__([a-z]+)", nm) else nm[:12])] += 1
    return c
names = sorted(e.name[:-11] for e in os.scandir(C) if e.name.endswith(".route.json"))
print("names with PIN:", sum("PIN" in n.upper() for n in names), "of", len(names))
tot = collections.Counter()
with Pool(16) as p:
    for c in p.imap_unordered(work, [names[i::128] for i in range(128)]): tot += c
for k, v in sorted(tot.items()): print(v, k)
