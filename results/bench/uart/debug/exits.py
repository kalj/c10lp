# #96 B: the exits Quartus uses from LE13 / LE15 (LE_BUFFER I26/I27 and I30/I31) over the whole corpus, by destination
# kind, and how many of those distinct switches are in the strict table released at 4bb6da5 (c10lp-bench). Read-only.
import json, os, re, collections, multiprocessing as mp
CORPUS = "/home/kalle/claude-c10lp-workdir/c10lp/out/fuzz_corpus"
STRICT = set(h for h in json.load(open("/home/kalle/claude-c10lp-workdir/c10lp-bench/out/strict_switches_goald.json")) if "->" in h)
SRC = re.compile(r"^LE_BUFFER_X\d+_Y\d+_N0_I(\d+)$")

def work(names):
    uses, builds = collections.Counter(), collections.Counter()
    for nm in names:
        try: rj = json.load(open(os.path.join(CORPUS, nm)))
        except (OSError, ValueError): continue
        seen = set()
        for pth in rj.get("paths", {}).values():
            ns = [x[0] for x in pth if isinstance(x, list) and x and isinstance(x[0], str)]
            for a, b in zip(ns, ns[1:]):
                m = SRC.match(a)
                if m and int(m[1]) in (26, 27, 30, 31, 0, 1, 12, 13): seen.add(f"{a}->{b}")
        for h in seen: uses[h] += 1
    return uses

if __name__ == "__main__":
    names = sorted(e.name for e in os.scandir(CORPUS) if e.name.endswith(".route.json"))
    chunks = [names[i::32] for i in range(32)]
    tot = collections.Counter()
    with mp.Pool(16) as p:
        for u in p.imap_unordered(work, chunks): tot.update(u)
    kind = lambda h: re.sub(r"_X\d+_Y\d+_N\d+_I\d+", "", h.split("->")[1]).replace("LOCAL_INTERCONNECT", "local line")
    out = {"builds": len(names)}
    for idx in (26, 27, 30, 31, 0, 1, 12, 13):
        hs = [h for h in tot if SRC.match(h.split("->")[0])[1] == str(idx)]
        by = collections.defaultdict(lambda: [0, 0, 0])
        for h in hs:
            k = kind(h); by[k][0] += 1; by[k][1] += h in STRICT; by[k][2] += tot[h]
        out[f"I{idx} (LE{idx // 2})"] = {k: {"distinct switches used": v[0], "certified (in the strict table)": v[1], "builds using them (sum)": v[2]} for k, v in sorted(by.items())}
    json.dump(out, open("/home/kalle/claude-c10lp-workdir/bench-run/exits/exits.json", "w"), indent=1)
    print(json.dumps(out, indent=1))
