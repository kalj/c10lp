#!/usr/bin/env python3
"""#77 whole-corpus code sweep (local; only the flag list leaves benny). For every certified PIP with a code (export at
4e382ac, bits.jsonl.gz), over every corpus build whose .route.json uses it: is each code bit set in the raw .rbf?
Controls: the 5,688 rim switches proven by identical designs (r3-296..300; all set expected) and a seeded wrong code
(a busy certified PIP with one bit moved one frame: must be flagged)."""
import gzip, json, os, sys, collections
from multiprocessing import Pool
CORPUS = "/home/kalle/claude-c10lp-workdir/c10lp/out/fuzz_corpus"
TABLE, GROUP, OUTF = os.environ["SW_TABLE"], os.environ["SW_GROUP"], os.environ["SW_OUT"]
PROVEN = set(json.load(open("/home/kalle/claude-c10lp-workdir/r3-301-run/proven_before.json")))
SEEDS0 = ["LE_BUFFER_X11_Y15_N0_I0->R4_X12_Y15_N0_I1", "LE_BUFFER_X11_Y20_N0_I0->R4_X12_Y20_N0_I2",
          "LE_BUFFER_X11_Y25_N0_I0->R4_X12_Y25_N0_I1", "LE_BUFFER_X11_Y5_N0_I0->R4_X12_Y5_N0_I1"]
grp = set(json.load(open(GROUP)))
code, status = {}, {}
for l in gzip.open(TABLE, "rt"):
    e = json.loads(l)
    if e["bits"] and (e["pip"] in grp or e["pip"] in PROVEN or e["pip"] in SEEDS0):
        code[e["pip"]] = [tuple(b) for b in e["bits"]]; status[e["pip"]] = ("control (proven) " if e["pip"] in PROVEN and e["pip"] not in grp else "") + e["status"]
def work(names):
    acc = {}
    for nm in names:
        try:
            rj = json.load(open(os.path.join(CORPUS, nm + ".route.json"))); rbf = open(os.path.join(CORPUS, nm + ".rbf"), "rb").read()
        except (OSError, ValueError):
            continue
        used = set()
        for pth in rj.get("paths", {}).values():
            ns = [x[0] for x in pth if isinstance(x, list) and x and isinstance(x[0], str)]
            used |= {f"{a}->{b}" for a, b in zip(ns, ns[1:])}
        for p in used:
            for key, c in ((p, code.get(p)), (p + "#seeded", SEEDC.get(p))):
                if not c: continue
                s = [rbf[32 + f * 255 + b] >> q & 1 for f, b, q in c]
                a = acc.setdefault(key, [0, 0, 0, 0, [0] * len(c)])
                a[0] += 1; a[1 if all(s) else 3 if not any(s) else 2] += 1
                for i, v in enumerate(s):
                    a[4][i] += 1 - v
    return acc
SEEDS = SEEDS0
SEEDC = {p: [(code[p][0][0] + 1, code[p][0][1], code[p][0][2])] + code[p][1:] for p in SEEDS}
if __name__ == "__main__":
    names = sorted(e.name[:-11] for e in os.scandir(CORPUS) if e.name.endswith(".route.json"))
    chunks = [names[i::64] for i in range(64)]
    tot = {}
    with Pool(int(sys.argv[1]) if len(sys.argv) > 1 else 8) as pool:
        for acc in pool.imap_unordered(work, chunks):
            for k, a in acc.items():
                t = tot.setdefault(k, [0, 0, 0, 0, [0] * len(a[4])])
                for i in range(4): t[i] += a[i]
                t[4] = [x + y for x, y in zip(t[4], a[4])]
    proven = set(json.load(open("/home/kalle/claude-c10lp-workdir/r3-301-run/proven_before.json")))
    flags = []
    for k, (u, al, so, no, pb) in sorted(tot.items()):
        if so or no:
            p = k.split("#")[0]
            flags.append({"pip": k, "status": status[p][:80], "uses": u, "all set": al, "some clear": so, "all clear": no,
                          "clear per code bit": [{"bit": list(b), "clear": n} for b, n in zip(SEEDC[p] if k.endswith("#seeded") else code[p], pb)],
                          "identical-design proven": p in proven})
    cert_used = sum(1 for k in tot if "#" not in k)
    pc = [k for k in tot if k in proven]
    summ = {"certified PIPs with a code": len(code), 
            
            
            "control: proven PIPs used / flagged": [len(pc), sum(1 for f in flags if f["identical-design proven"])],
            "control: seeded wrong codes used / flagged": [sum(1 for k in tot if k.endswith("#seeded")), sum(1 for f in flags if f["pip"].endswith("#seeded"))],
            "builds": len(names)}
    by = collections.Counter(f["status"].split("(")[0].strip() for f in flags if "#" not in f["pip"])
    summ["flagged by status"] = dict(by.most_common())
    summ["group"] = GROUP; summ["table"] = TABLE; summ["group size"] = len(grp)
    summ["group PIPs used"] = sum(1 for k in tot if k in grp)
    summ["group flagged"] = sum(1 for f in flags if f["pip"] in grp)
    summ["group passed (used, every code bit set in every use)"] = summ["group PIPs used"] - summ["group flagged"]
    summ["group not used in the corpus (no verdict)"] = len(grp) - summ["group PIPs used"]
    fl_ = {f["pip"] for f in flags}
    perpip = {p: ("flag" if p in fl_ else "pass" if p in tot else "unused") for p in sorted(grp)}
    json.dump({"summary": summ, "flags": [f for f in flags if f["pip"] in grp or f["pip"].endswith("#seeded") or f["identical-design proven"]],
               "per PIP (pass / flag / unused)": perpip, "uses": {p: tot[p][0] for p in sorted(grp) if p in tot}}, open(OUTF, "w"), indent=0)
    print(json.dumps(summ, indent=1))
