# r4left.py (Tycho 2 Jan ~17:15, exploratory, no builds; the answers have been seen, so anything found is a HYPOTHESIS needing new positions).
# gapx's R4->R4 classes: which columns lie between the two wires' columns (LAB columns from basegen.labs(); an x in the interior with no LAB
# anchor = a block column), and which anchor column c(u.x, v.x) makes every measured position of a class agree (relative bits equal), for
# candidate rules stated in words. Reads gapx-run/key/SEL.json and A_local/B_local (bits, local); prints counts and PIP names only.
import sys, json, re, collections
sys.path[:0] = ["mapping", "lib", "flow"]; import classsolve as CS, basegen as B
sys.path.insert(0, "lib"); import r4r4model as RM
G = "/home/kalle/claude-c10lp-workdir/gapx-run"; anc = {(x, y): (f0, l0) for (x, y), f0, l0 in B.labs()}
labx = sorted({x for x, y in anc}); xs = range(min(labx), max(labx) + 1); block = [x for x in xs if x not in labx]
print("LAB columns", len(labx), "| interior columns without a LAB anchor (block columns):", block)
SEL = json.load(open(G + "/key/SEL.json"))["R4>R4"]; L = {r: json.load(open(G + "/%s_local.json" % r)) for r in "AB"}
dis = set(re.search(r"'(R4\|[^']+)'", l).group(1) for l in open(G + "/logs/predict.log") if l.startswith("disagree"))
def xy(w): p = CS.parse(w); return p[1], p[2]
def rel(p, cx):
    u, v = p.split("->"); (ux, uy), (vx, vy) = xy(u), xy(v); a = CS.vanchor(cx, vy, anc)
    near = next((L[r][p]["near"] for r in "AB" if p in L[r] and L[r][p].get("near")), None)
    return None if a is None or near is None else frozenset((f - a[0], w - a[1]) for f, w in near)
def labs_between(a, b): lo, hi = min(a, b), max(a, b); return [x for x in labx if lo < x < hi]
RULES = {
  "drive_lab (the current rule)": lambda ux, vx: RM.drive_lab(ux, vx),
  "v's column": lambda ux, vx: vx,
  "u's column": lambda ux, vx: ux,
  "u's column - 1": lambda ux, vx: ux - 1,
  "3 LAB columns past v toward u (block columns skipped)": lambda ux, vx: (sorted(x for x in labx if x > vx)[2] if vx < ux else None),
  "1 LAB column before u toward v (block columns skipped)": lambda ux, vx: (max(x for x in labx if x < ux) if vx < ux else None),
}
T = collections.Counter(); seen = collections.Counter()
for kk, e in sorted(SEL.items()):
    st = "disagree" if kk in dis else "agree"; pos = e["learn"] + e["test"]
    ex = e["learn"][0]; (ux, _), (vx, _) = xy(ex.split("->")[0]), xy(ex.split("->")[1]); d = "left" if vx < ux else "right"
    btw = {p: [x for x in block if min(xy(p.split("->")[0])[0], xy(p.split("->")[1])[0]) < x < max(xy(p.split("->")[0])[0], xy(p.split("->")[1])[0]) + 1] for p in pos}
    anyblock = any(btw.values()); seen[(st, d, "a block column between the wires (or at u's column) at some position" if anyblock else "no block column between")] += 1
    for nm, f in RULES.items():
        rs = []
        for p in pos:
            (pux, _), (pvx, _) = xy(p.split("->")[0]), xy(p.split("->")[1]); c = f(pux, pvx)
            rs.append(rel(p, c) if c is not None else None)
        got = [r for r in rs if r is not None]
        ok = len(got) >= 2 and len(set(got)) == 1
        T[(st, d, nm, "positions agree" if ok else ("too few answers / no anchor" if len(got) < 2 else "differ"))] += 1
for k, n in sorted(seen.items()): print(k, n)
for k, n in sorted(T.items()): print(k, n)
print("the 16 disagreeing classes:", sorted(dis))
