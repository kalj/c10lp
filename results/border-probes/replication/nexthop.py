#!/usr/bin/env python3
"""#74 next-hop test (coordinator 30 Dec 21:55): are the replicated C4 Y0 far-flag cells the cells of the probe path's
NEXT hop (C4_X*_Y0 -> LOCAL_INTERCONNECT_X*_Y1, no model / table code) rather than of the C4 Y0 switch?
For ~40 replicated far flags from the banded columns: force u -> v with the path leaving v by a DIFFERENT next node
(the usual one is marked used for the planner), 8 tries, and 3 tries with the usual next node as a baseline; read the
switch's flagged cells (frame, unrolled row) in each honoured build. Expectation if the cells are the next hop's: set
with the usual next hop, not with another. Bits are read locally only; the output has counts and node names.
Run in c10lp-brepl (6c98331) with C10LP_GOALD=1, C10LP_FUZZ_ROUTED_FILE, C10LP_FUZZ=out/nexthop_builds."""
import sys, os, json, glob, random, collections
from concurrent.futures import ThreadPoolExecutor
sys.path[:0] = ["mapping", "lib", "flow"]
import rcffuzz, routegraph as G
W = "/home/kalle/claude-c10lp-workdir"; D = W + "/nexthop"
NEW, OLD, PACK, NETS, SEED = 8, 3, 5, 20, 990100
sel = json.load(open(D + "/selection.json"))           # {switch: {"cells": [[f, r]...], "old next": node}}
P = rcffuzz.Planner(); rnd = random.Random(SEED)
tasks = [(k, "new") for k in sel for _ in range(NEW)] + [(k, "old") for k in sel for _ in range(OLD)]
rnd.shuffle(tasks)
jobs, bi, nopath = [], 0, collections.Counter()
while tasks:
    group, rest, srcs = [], [], set()
    for t in tasks:
        u = t[0].split("->")[0]
        if len(group) < PACK and u not in srcs and t[0] not in {g[0] for g in group}: group.append(t); srcs.add(u)
        else: rest.append(t)
    s = SEED * 1000 + bi; r2 = random.Random(s)
    ctx = P.plan(max(0, NETS - len(group)), r2)
    used = {n for _u, _v, p, _s, _d, _q in ctx for n in p}
    used_le = {z for _u, _v, _p, sl, dl, _q in ctx for z in (sl, dl)}
    nets, tags = [], []
    for k, mode in group:
        u, v = k.split("->"); old = sel[k]["old next"]
        r = None
        for _ in range(6):                               # a few draws for the wanted next node
            rr = P.net(u, v, used | ({old} if mode == "new" else set()), used_le, r2)
            if rr and (rr[0][rr[0].index(v) + 1] == old) == (mode == "old"):
                r = rr; break
        if r: nets.append((u, v) + tuple(r)); tags.append((k, mode)); used |= set(r[0]); used_le |= {r[1], r[2]}
        else: nopath[(k, mode)] += 1
    if nets: jobs.append((nets + ctx, s, tags))
    tasks, bi = rest, bi + 1
print(len(jobs), "builds planned;", sum(nopath.values()), "tries without a path", flush=True)
F = os.environ["C10LP_FUZZ"]
def one(j):
    plan, s, tags = j
    rcffuzz.build(plan, s)
    spec = "-".join(f"{p_[3][0]}_{p_[3][1]}_{p_[3][2]}_{p_[4][0]}_{p_[4][1]}_{p_[4][2]}" for p_ in plan)
    import xdev
    nm = xdev.Job("c10_016", f"fz:{s}:{spec}", (10, 10, 0), "vidor").name
    rp = os.path.join(F, nm + ".route.json")
    if not os.path.exists(rp): return []
    rj = json.load(open(rp)); rbf = open(rp[:-len(".route.json")] + ".rbf", "rb").read(); out = []
    for k, mode in tags:
        if rj.get("forced", {}).get(k) is not True: out.append((k, mode, None, None)); continue
        p = [x if isinstance(x, str) else x[0] for x in rj["forced_path"][k]]; v = k.split("->")[1]
        nx = p[p.index(v) + 1] if v in p and p.index(v) + 1 < len(p) else None
        on = 0
        for fr, row in sel[k]["cells"]:
            c = G.cell_of(fr, row)
            on += bool(c and (rbf[32 + c[0] * 255 + c[1]] >> c[2]) & 1)
        out.append((k, mode, nx, on))
    return out
res = collections.defaultdict(lambda: {"new": [], "old": [], "not honoured": collections.Counter()})
done = 0
with ThreadPoolExecutor(8) as ex:
    for out in ex.map(one, jobs):
        done += 1
        for k, mode, nx, on in out:
            if on is None: res[k]["not honoured"][mode] += 1
            else: res[k][mode].append({"next": nx, "flagged cells set": on, "of": len(sel[k]["cells"])})
        if done % 20 == 0: print(done, "builds", flush=True)
json.dump({k: {**v, "not honoured": dict(v["not honoured"]), "no path": {m: nopath[(k, m)] for m in ("new", "old")}}
           for k, v in res.items()}, open(D + "/nexthop.json", "w"), indent=1)
c = collections.Counter()
for k, v in res.items():
    for mode in ("new", "old"):
        for b in v[mode]:
            c[(mode, "all set" if b["flagged cells set"] == b["of"] else "none set" if b["flagged cells set"] == 0 else "some set")] += 1
print("per honoured build:", dict(sorted(c.items())))
