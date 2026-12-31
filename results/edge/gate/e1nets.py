"""(e) item 2b: in the builds where a routed path starts at C4_X3_Y1_N0_I20, the path's net and whether the record
shows any use of the pad X3_Y0 N1 or of another input of the wire's mux (from the strict table at 0aa0f1a)."""
import json, os, collections, re
from multiprocessing import Pool
W = "/home/kalle/claude-c10lp-workdir"; C = W + "/c10lp/out/fuzz_corpus"; V = "C4_X3_Y1_N0_I20"
T = json.load(open(W + "/c10lp-ev4/out/strict_switches_goald.json"))
MUX = sorted(h.split("->")[0] for h in T if h.endswith("->" + V))
def work(names):
    c = collections.Counter()
    for nm in names:
        try: rj = json.load(open(f"{C}/{nm}.route.json"))
        except (OSError, ValueError): continue
        st = None; nodes = set(); netv = set()
        for net, pth in rj.get("paths", {}).items():
            ns = [x[0] for x in pth if isinstance(x, list) and x and isinstance(x[0], str)]
            nodes |= set(ns)
            if ns and ns[0] == V: st = 1; netv.add(re.sub(r"#\d+$", "", net))
        if not st: continue
        c["builds"] += 1
        for n in netv: c["net " + n] += 1
        c["pad IO_DATAIN_X3_Y0_N1 in the record"] += any(x.startswith("IO_DATAIN_X3_Y0_N1_") for x in nodes)
        c["another mux input of the wire in the record"] += any(u in nodes for u in MUX if not u.startswith("IO_DATAIN_X3_Y0_N1_"))
        c["any IO_DATAIN_X3_Y0 node in the record"] += any(x.startswith("IO_DATAIN_X3_Y0") for x in nodes)
    return c
names = sorted(e.name[:-11] for e in os.scandir(C) if e.name.endswith(".route.json"))
tot = collections.Counter()
with Pool(16) as p:
    for c in p.imap_unordered(work, [names[i::128] for i in range(128)]): tot += c
print("mux inputs into", V, "in the strict table:", MUX)
for k, v in tot.most_common(): print(v, k)
