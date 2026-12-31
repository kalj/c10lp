# #96 / edge exits (Tycho, 31 Dec): why are well-observed LE_BUFFER -> R4 / C4 exits uncertified in the bottom-left corner
# (X1-X3, Y1-Y4) and in row Y20 (X1-X12), against a same-size control from the interior (X4-X12, Y5-Y12)?
# Per switch: corpus uses (builds), certify's own refusal reason (Strict.status, C10LP_GOALD=1), the goal-D class key
# (classsolve.key_of) and coverage.py's category for it. Read-only; run in a worktree at master 34e4f8d.
#   classify.py scan      -> uses.json (every used LE_BUFFER -> R4 / C4 switch in the three areas, builds per switch)
#   classify.py status    -> status.json (the uncertified ones: status, key, category)
import collections, json, os, random, re, sys
os.environ["C10LP_GOALD"] = "1"
C = os.environ.get("C10LP_WT", "/home/kalle/claude-c10lp-workdir/c10lp-115")
RUN = os.path.dirname(os.path.abspath(__file__))
CORPUS = "/home/kalle/claude-c10lp-workdir/c10lp/out/fuzz_corpus"
SRC = re.compile(r"^LE_BUFFER_X(\d+)_Y(\d+)_N0_I(\d+)$")

def area(x, y):
    if x <= 3 and y <= 4: return "corner"
    if y == 20 and x <= 12: return "row Y20"
    if 4 <= x <= 12 and 5 <= y <= 12: return "interior"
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
                if m and b.startswith(("R4_", "C4_")) and area(int(m[1]), int(m[2])): seen.add(f"{a}->{b}")
        for h in seen: uses[h] += 1
    return uses

def scan():
    import multiprocessing as mp
    names = sorted(e.name for e in os.scandir(CORPUS) if e.name.endswith(".route.json"))
    tot = collections.Counter()
    with mp.Pool(16) as p:
        for u in p.imap_unordered(work, [names[i::32] for i in range(32)]): tot.update(u)
    json.dump({"builds": len(names), "uses": dict(tot)}, open(os.path.join(RUN, "uses.json"), "w"))
    print(len(names), "builds,", len(tot), "switches")

def status():
    os.chdir(C)
    sys.path[:0] = [os.path.join(C, d) for d in ("mapping", "lib", "flow", "nextpnr")]
    import classsolve as CS, muxanalyse as MA, strictgap as SG
    strict = set(h for h in json.load(open("out/strict_switches_goald.json")) if "->" in h)
    acc = json.load(open("out/measured_classsolve_accepted.json"))
    solved = set()
    for f in ("measured_classsolve.json", "classsolve_worker.json"):
        if os.path.exists(f"out/{f}"): solved |= set(json.load(open(f"out/{f}")))
    d = json.load(open(os.path.join(RUN, "uses.json")))
    unc = {h: n for h, n in d["uses"].items() if h not in strict}
    by = collections.defaultdict(list)
    for h in unc:
        x, y, _ = map(int, SRC.match(h.split("->")[0]).groups()); by[area(x, y)].append(h)
    edge = by["corner"] + by["row Y20"]
    ctl = sorted(by["interior"]); random.Random(115).shuffle(ctl); ctl = sorted(ctl[:len(edge)])
    out = {}
    for a, hs in (("corner", by["corner"]), ("row Y20", by["row Y20"]), ("interior (control)", ctl)):
        for h in hs:
            u, v = h.split("->")
            st = SG.st.status(u, v)
            k = CS.key_of(u, v, SG.st.anc, MA)
            ks = "|".join(map(str, k)) if k else None
            cat = ("no class key" if not ks else "accepted, but certify refuses it" if ks in acc
                   else "solved, not accepted" if ks in solved else "never solved")
            out[h] = {"area": a, "uses": unc[h], "status": st, "key": ks, "coverage": cat,
                      "kind": v.split("_X")[0]}
    json.dump({"uncertified per area": {a: len(v) for a, v in by.items()}, "control size": len(ctl), "switches": out},
              open(os.path.join(RUN, "status.json"), "w"), indent=0)
    for a in ("corner", "row Y20", "interior (control)"):
        c = collections.Counter((r["status"][:90], r["coverage"]) for r in out.values() if r["area"] == a)
        print("==", a, sum(c.values()))
        for k, n in c.most_common(): print(f"  {n:5d}  {k}")

if __name__ == "__main__":
    {"scan": scan, "status": status}[sys.argv[1]]()
