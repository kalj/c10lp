"""m9k-read steps 3 + 4: the other 55 blocks of 200 measurement builds must read as unused with no config problem;
20 builds with one seeded config or contents bit flipped in the used block must be reported."""
import sys, os, json, glob, random, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import read1 as R1
import m9kblock as M, m9kpatch, xdev
fs = [(f, w) for d, w in R1.SRC for f in sorted(glob.glob(d + "/*.route.json"))]
rnd = random.Random(31); pick = rnd.sample(fs, 200)
SITES = [f"X{x}_Y{y}" for x in (13, 25) for y in range(1, 29)]
s3 = collections.Counter(); bad3 = []; unnamed = collections.Counter()
for f, w in pick:
    d = json.load(open(f)); site = d["design"].split(":")[2]; rbf = open(R1.rbf_of(f, w, d), "rb").read()
    for s in SITES:
        if s == site: continue
        r = M.read(rbf, s); cfg = [p for p in r["problems"] if "without a name" not in p]
        s3[("used" if r["used"] else "unused", "config problem" if cfg else "no config problem")] += 1
        if r["used"] or cfg: bad3.append((os.path.basename(f), s, r["problems"][:2]))
        unnamed["with unnamed set bits" if r["unknown"] else "none"] += 1
print("step 3:", dict(s3), dict(unnamed), bad3[:5])
def flip(b, c): b = bytearray(b); b[32 + c[0] * 255 + c[1]] ^= 1 << c[2]; return bytes(b)
res = collections.Counter(); miss = []
for k, (f, w) in enumerate(rnd.sample(fs, 20)):
    d = json.load(open(f)); _, l, site, seed = d["design"].split(":")[:4]; rbf = open(R1.rbf_of(f, w, d), "rb").read()
    wd, dp = map(int, l.split("x")); want = xdev.rom_words(seed, wd, dp); lay = (18, 512) if (wd, dp) == (9, 512) else (wd, dp)
    base = M.read(rbf, site)
    if k % 2 == 0:
        o = rnd.choice(sorted(M.NAMED)); c = M.cell(site, o); kind = f"config {o}"
        r = M.read(flip(rbf, c), site); caught = r["problems"] != base["problems"] or r["layout"] != base["layout"]
    else:
        a, b = rnd.randrange(dp), rnd.randrange(wd); c = m9kpatch.cell(site, a, b, lay); kind = f"contents word {a} bit {b}"
        r = M.read(flip(rbf, c), site); caught = r["words"] != want and [i for i, (x, y) in enumerate(zip(r["words"], want)) if x != y] == [a]
    res["reported" if caught else "MISSED"] += 1
    if not caught: miss.append((os.path.basename(f), kind))
print("step 4:", dict(res), miss)
# Tycho's clock control: 20 builds with one of the two clock select cells flipped: must read as another source or a problem
cr = collections.Counter(); cm = []
for f, w in rnd.sample(fs, 20):
    d = json.load(open(f)); site = d["design"].split(":")[2]; rbf = open(R1.rbf_of(f, w, d), "rb").read()
    b = M.read(rbf, site); o = rnd.choice([(-11, -32), (-10, -32)]); r = M.read(flip(rbf, M.cell(site, o)), site)
    ok = r["clock"] != b["clock"] or any("clock" in p for p in r["problems"])
    cr[(b["clock"], str(o), r["clock"] or "problem") if ok else "MISSED"] += 1
    if not ok: cm.append(os.path.basename(f))
print("clock control:", dict(cr), cm)
