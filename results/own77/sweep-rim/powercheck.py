"""Power check (Kepler's point 4): the rerun's protocol (pooled flaws21* builds at 4e382ac; honoured = builds whose
forced map has the hop; controls = builds forcing u->v2, v2 != v, that route nothing into v) must flag a known code
cell as 'a far cell the code lacks' when that cell is removed from the code. For each hop and each of its code cells c
(seeded control: c dropped from the code), c counts as an unexplained set cell in a build when the raw .rbf has c set
and no other PIP of that build's routes owns c in the table (the rerun's subtraction of what the build's own routes
explain, with the hop's own code minus c)."""
import json, gzip, os, collections
OUT = "/home/kalle/claude-c10lp-workdir/c10lp-own77/out"
dirs = [os.path.join(OUT, d) for d in ("flaws21_builds", "flaws21b_1302077_builds", "flaws21b_1303077_builds")]
fl = json.load(open("flaws21.json"))
code = {}
for l in gzip.open("bits.jsonl.gz", "rt"):              # the 4e382ac export: the table the rerun ran under
    e = json.loads(l)
    if e["bits"]: code[e["pip"]] = [tuple(b) for b in e["bits"]]
builds = []
for d in dirs:
    for n in os.listdir(d):
        if n.endswith(".route.json"):
            rj = json.load(open(os.path.join(d, n))); pips = set()
            for pth in rj.get("paths", {}).values():
                ns = [x[0] for x in pth if isinstance(x, list) and x and isinstance(x[0], str)]
                pips |= {f"{a}->{b}" for a, b in zip(ns, ns[1:])}
            nodes = {x.split("->")[1] for x in pips}
            builds.append((os.path.join(d, n[:-11]), set((rj.get("forced") or {}).keys()), pips, nodes))
print(len(builds), "builds pooled")
rows = []
for h in fl:
    u, v = h.split("->")
    if h not in code: print(h, ": no code in the table"); continue
    hon = [b for b in builds if h in b[1]]
    ctl = [b for b in builds if any(k.startswith(u + "->") and k != h for k in b[1]) and h not in b[1] and v not in b[3]]
    if not hon or len(ctl) < 2: continue
    for c in code[h]:
        def unexpl(b):
            rbf = open(b[0] + ".rbf", "rb").read()
            if not (rbf[32 + c[0] * 255 + c[1]] >> c[2]) & 1: return False
            return not any(c in code.get(p, ()) for p in b[2] if p != h)
        nh = sum(unexpl(b) for b in hon); nc = sum(unexpl(b) for b in ctl)
        rows.append((h, c, nh, len(hon), nc, len(ctl)))
        print(f"{h[:58]:58s} seeded-out cell {c}: set & unexplained in {nh}/{len(hon)} honoured, {nc}/{len(ctl)} controls ->",
              "FLAGGED" if nh >= 0.9 * len(hon) and nc == 0 else "not flagged")
f = sum(1 for r in rows if r[2] >= 0.9 * r[3] and r[4] == 0)
print(f"seeded controls flagged: {f} of {len(rows)} (hop, cell) pairs over {len({r[0] for r in rows})} hops")
