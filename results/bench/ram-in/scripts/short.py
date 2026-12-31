# per RAM position: which lines each input pin can use (switch into the line with >= 10 uses on the even AND on the odd seeds, or released
# in out/entry106_codes.json), and the write enable's switches LI -> M4K_LEFT_CONTROL_INPUT I11 with enough uses; pins from
# m9kramports.uses() (the port each net ends on)    short.py [MIN]
import json, glob, collections, sys, re, os
C = "/home/kalle/claude-c10lp-workdir/c10lp-ram106"; R = "/home/kalle/claude-c10lp-workdir/ram106-run"
os.chdir(C); sys.path[:0] = [C + "/mapping", C + "/lib", C + "/flow"]
import m9kramports as P
MIN = int(sys.argv[1]) if len(sys.argv) > 1 else 10
rel = json.load(open("out/entry106_codes.json")); relh = set(rel.get("codes", rel)) if isinstance(rel, dict) else set()
use = collections.defaultdict(lambda: [0, 0]); pinline = collections.defaultdict(set); we = collections.defaultdict(lambda: [0, 0])
for f in glob.glob(C + "/out/builds/c10_016__ramp-sdpold-X*_Y*-s*__*.rcfroutes.json"):
    m = re.search(r"ramp-sdpold-(X\d+_Y\d+)-s(\d+)__", f); site, seed = m[1], int(m[2])
    if not 200 <= seed <= 499: continue
    half = seed % 2
    rbf = f[:-len(".rcfroutes.json")] + ".rbf"
    pins = P.uses(rbf)                                 # {pin: line index, or "LI_I..>CI_I.." for WE}
    d = json.load(open(f))
    for bl in d["nets"].values():
        for b in bl:
            p = b["path"]
            for a, c in zip(p, p[1:]):
                if c.startswith(f"LOCAL_INTERCONNECT_{site}_") and not a.startswith("M4K_BUFFER"):
                    use[(site, f"{a}->{c}")][half] += 1
                if c.startswith(f"M4K_LEFT_CONTROL_INPUT_{site}_") and c.endswith("_I11"):
                    we[(site, f"{a}->{c}")][half] += 1
    for pin, line in pins.items():
        if pin != "WE": pinline[(site, pin)].add(line)
ok = lambda k, u: (u[0] >= MIN and u[1] >= MIN) or k[1] in relh
good_lines = collections.defaultdict(set)
for k, u in use.items():
    if ok(k, u): good_lines[k[0]].add(k[1].split("->")[1].rsplit("_I", 1)[1])
out = {}
for site in sorted({k[0] for k in pinline}):
    pins = sorted({p for s, p in pinline if s == site}, key=lambda p: (p[0], int(p[1:]) if p[1:].isdigit() else 0))
    row = {p: sorted(set(pinline[(site, p)]) & good_lines[site], key=int) for p in pins}
    wes = sorted(k[1] for k, u in we.items() if k[0] == site and ok(k, u))
    out[site] = {"lines per pin (usable)": {p: len(v) for p, v in row.items()}, "short (< 4)": {p: v for p, v in row.items() if len(v) < 4},
                 "WE switches with enough uses": wes, "WE switches seen": {k[1]: u for k, u in we.items() if k[0] == site}}
    print(site, "short:", {p: len(v) for p, v in row.items() if len(v) < 4}, "| WE ok:", len(wes), "seen:", len(out[site]["WE switches seen"]))
json.dump(out, open(R + f"/short_min{MIN}.json", "w"), indent=1)
