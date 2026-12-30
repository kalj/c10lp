#!/usr/bin/env python3
"""exact-hop forcing of the 120 hops tiersample --farspan never forced (112 without a long wire, dropped before
planning; 8 without a path), coordinator OK 30 Dec 20:45: existence only, route records kept, no bits read.
Per build up to 5 targets (distinct sources), each planned with rcffuzz.Planner().net as tiersample does, plus
random context nets; 6 tries per hop (no-path tries counted). Run in c10lp-bprobe2 with C10LP_GOALD=1,
C10LP_FUZZ_ALLSLOTS=1, C10LP_FUZZ_ROUTED_FILE, C10LP_FUZZ=out/exforce3_builds. Writes exforce/force120.json."""
import sys, json, random, collections
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, "mapping"); import rcffuzz
D = "/home/kalle/claude-c10lp-workdir/exforce"
T = json.load(open(D + "/not_tried.json")); TRIES, PACK, NETS, SEED = 6, 5, 20, 905100
P = rcffuzz.Planner(); rnd = random.Random(SEED)
tasks = [h for h in T for _ in range(TRIES)]; rnd.shuffle(tasks)
res = {h: {"tries": 0, "no path": 0, "honoured": 0, "msgs": collections.Counter()} for h in T}
jobs, bi = [], 0
while tasks:
    group, rest, srcs = [], [], set()
    for h in tasks:
        u = h.split("->")[0]
        if len(group) < PACK and h not in group and u not in srcs: group.append(h); srcs.add(u)
        else: rest.append(h)
    s = SEED * 1000 + bi; r2 = random.Random(s)
    ctx = P.plan(max(0, NETS - len(group)), r2)
    used = {n for _u, _v, p, _s, _d, _q in ctx for n in p}
    used_le = {z for _u, _v, _p, sl, dl, _q in ctx for z in (sl, dl)}
    nets = []
    for h in group:
        u, v = h.split("->"); r = P.net(u, v, used, used_le, r2)
        if r: nets.append((u, v) + tuple(r)); used |= set(r[0]); used_le |= {r[1], r[2]}
        else: res[h]["no path"] += 1
    if nets: jobs.append((nets + ctx, s, [f"{n[0]}->{n[1]}" for n in nets]))
    tasks, bi = rest, bi + 1
print(len(jobs), "builds planned for", len(T), "hops", flush=True)
def one(j):
    plan, s, hs = j; rj = rcffuzz.build(plan, s); return hs, rj
done = 0
with ThreadPoolExecutor(8) as ex:
    for hs, rj in ex.map(one, jobs):
        done += 1; fo = rj.get("forced") or {}; fm = rj.get("forced_msg") or {}
        for h in hs:
            res[h]["tries"] += 1
            if fo.get(h) is True: res[h]["honoured"] += 1
            else: res[h]["msgs"][str(fm.get(h, rj.get("error", "?")))[:80]] += 1
        if done % 20 == 0: print(done, "builds", flush=True)
out = {h: {**v, "msgs": dict(v["msgs"])} for h, v in res.items()}
json.dump(out, open(D + "/force120.json", "w"), indent=1)
c = collections.Counter("honoured" if v["honoured"] else "refused every try" if v["tries"] else "no path" for v in res.values())
print("done:", dict(c))
