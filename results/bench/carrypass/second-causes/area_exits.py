# #96 second causes (Tycho 31 Dec, (a)): the exits Quartus uses from the LE output buffers of the LABs in the bottom-left
# corner (X1-X3, Y1-Y4) and in row Y20 above the hole (X1-X12), against interior LABs (X4-X12, Y5-Y12, no M9K column),
# by destination kind; and how many of those distinct switches are in the strict table released at 4bb6da5. Also per
# source LE for the LEs named in the unroutable arcs. Counts only; read-only over the corpus.
import json, os, re, collections, multiprocessing as mp
CORPUS = "/home/kalle/claude-c10lp-workdir/c10lp/out/fuzz_corpus"
STRICT = set(h for h in json.load(open("/home/kalle/claude-c10lp-workdir/c10lp-bench/out/strict_switches_goald.json")) if "->" in h)
SRC = re.compile(r"^LE_BUFFER_X(\d+)_Y(\d+)_N0_I(\d+)$")

def area(x, y):
    if x <= 3 and y <= 4: return "corner X1-X3 Y1-Y4"
    if y == 20 and x <= 12: return "row Y20 X1-X12"
    if 4 <= x <= 12 and 5 <= y <= 12: return "interior X4-X12 Y5-Y12"
    return None

def work(names):
    uses = collections.Counter()
    for nm in names:
        try: rj = json.load(open(os.path.join(CORPUS, nm)))
        except (OSError, ValueError): continue
        seen = set()
        for pth in rj.get("paths", {}).values():
            ns = [x[0] for x in pth if isinstance(x, list) and x and isinstance(x[0], str)]
            for a, b in zip(ns, ns[1:]):
                m = SRC.match(a)
                if m and area(int(m[1]), int(m[2])): seen.add(f"{a}->{b}")
        for h in seen: uses[h] += 1
    return uses

def all_exits():
    """every LE_BUFFER -> X switch of the strict table in these areas (the table's exits, used or not)"""
    return [h for h in STRICT if SRC.match(h.split("->")[0]) and area(*map(int, SRC.match(h.split("->")[0]).groups()[:2]))]

if __name__ == "__main__":
    names = sorted(e.name for e in os.scandir(CORPUS) if e.name.endswith(".route.json"))
    chunks = [names[i::32] for i in range(32)]
    tot = collections.Counter()
    with mp.Pool(16) as p:
        for u in p.imap_unordered(work, chunks): tot.update(u)
    kind = lambda h: re.sub(r"_X\d+_Y\d+_N\d+_I\d+", "", h.split("->")[1]).replace("LOCAL_INTERCONNECT", "local line")
    labs = collections.defaultdict(set)
    by = collections.defaultdict(lambda: [0, 0, 0])
    perle = collections.defaultdict(lambda: [0, 0, 0])
    for h in tot:
        x, y, i = map(int, SRC.match(h.split("->")[0]).groups())
        a = area(x, y); k = kind(h); labs[a].add((x, y))
        by[(a, k)][0] += 1; by[(a, k)][1] += h in STRICT; by[(a, k)][2] += tot[h]
        perle[(f"X{x}Y{y}", f"LE{i // 2}", k)][0] += 1; perle[(f"X{x}Y{y}", f"LE{i // 2}", k)][1] += h in STRICT; perle[(f"X{x}Y{y}", f"LE{i // 2}", k)][2] += tot[h]
    out = {"builds": len(names), "areas": {}}
    for a in sorted(labs):
        n = len(labs[a])
        out["areas"][a] = {"LABs with any exit used": n,
                           "by kind": {k: {"distinct switches used": v[0], "certified": v[1], "builds using them (sum)": v[2],
                                           "per LAB: distinct used": round(v[0] / n, 1), "per LAB: certified": round(v[1] / n, 1),
                                           "per LAB: uses": round(v[2] / n)} for (aa, k), v in sorted(by.items()) if aa == a}}
    named = json.load(open("/home/kalle/claude-c10lp-workdir/bench-run/noroute_all.json"))
    want = sorted({tuple(re.match(r"(X\d+Y\d+)/(LE\d+)_", r["source"]).groups()) for r in named})
    out["named source LEs"] = {f"{lab}/{le}": {k: {"distinct used": v[0], "certified": v[1], "uses": v[2]} for (l2, e2, k), v in sorted(perle.items()) if (l2, e2) == (lab, le)}
                               for lab, le in want if any((l2, e2) == (lab, le) for (l2, e2, _) in perle)}
    json.dump(out, open("/home/kalle/claude-c10lp-workdir/bench-run/carrypass/areas/area_exits.json", "w"), indent=1)
    print(json.dumps(out["areas"], indent=1))
