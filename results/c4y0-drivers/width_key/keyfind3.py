"""c4y0-drivers item 1: what does the class key miss?  For candidate extra features, recompute the class codes (majority,
two-site rule) and count hops whose class code = own code, among the 348 that differed and the 6,753 that agreed."""
import sys, collections, json, re
src = open("c4chk.py").read(); pre = src.split("# seeded codes")[0]
sys.argv = ["x", "/tmp/none"]; g = {"__name__": "x"}; exec(pre, g)
big, rel, key, GROUP, HOP, R = g["big"], g["rel"], g["key"], g["GROUP"], g["HOP"], g["R"]
T = json.load(open("/home/kalle/claude-c10lp-workdir/c4drv/chk/corpus_check.json"))["tests"]
diff = [h for h, x in GROUP.items() if x == "own code differs: class code"]
ok222 = {h for h in diff if T.get("OWN:" + h, {}).get("sweep") == "pass" and T["OWN:" + h]["dual bucket"] == "0"}
agree = [h for h, x in GROUP.items() if x == "class code = own code"]
NL = [x for x in range(0, 45) if R._col_frame(x) is None]
def nearest_nonlab(x): return min((abs(x - c), c) for c in NL if c not in (0,))[1]
LABS = [x for x in range(0, 45) if R._col_frame(x) is not None]
def width(x):
    if R._col_frame(x) is None: return None
    n = next((c for c in LABS if c > x), None); return (R._col_frame(n) - R._col_frame(x)) if n else None
F = {
  "width of x": lambda h, m: (width(int(m[5])),),
  "widths of x-1, x": lambda h, m: (width(int(m[5]) - 1), width(int(m[5]))),
  "widths of x-1, x, x+1": lambda h, m: (width(int(m[5]) - 1), width(int(m[5])), width(int(m[5]) + 1)),
  "x+1 is LAB, width of x": lambda h, m: (R._col_frame(int(m[5]) + 1) is None, width(int(m[5]))),
  "base": lambda h, m: (),
  "x mod 16": lambda h, m: (int(m[5]) % 16,),
  "dest x (one class per column, for reference)": lambda h, m: (int(m[5]),),
  "dist to nearest non-LAB column": lambda h, m: (int(m[5]) - nearest_nonlab(int(m[5])),),
  "src x mod 8": lambda h, m: (int(m[2]) % 8,),
  "dest I parity": lambda h, m: (int(m[6]) % 2,),
  "dest I mod 4": lambda h, m: (int(m[6]) % 4,),
  "src I mod 4": lambda h, m: (int(m[4]) % 4,),
  "nonlab neighbour left/right": lambda h, m: (R._col_frame(int(m[5]) - 1) is None, R._col_frame(int(m[5]) + 1) is None),
}
for name, f in F.items():
    cls = collections.defaultdict(collections.Counter); ownr = {}
    for h, v in big.items():
        if v["cells"]:
            k, r = rel(h, v["cells"]); m = HOP.match(h); k = k + f(h, m); cls[k][r] += 1; ownr[h] = (k, r)
    def cc(h):
        k, r = ownr[h]; c = cls[k]
        if sum(c.values()) == 2 and len(c) == 2:
            a, b = sorted(c, key=len); return a if a < b else None
        return c.most_common(1)[0][0]
    eq = lambda hs: sum(1 for h in hs if h in ownr and cc(h) == ownr[h][1])
    print(f"{name:32s} 222: {eq(ok222):4d}  all 348 differing: {eq(diff):4d}  6,753 agreeing: {eq(agree):5d}  classes {len(cls)}")
