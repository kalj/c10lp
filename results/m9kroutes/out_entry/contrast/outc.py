#!/usr/bin/env python3
"""M9K output contrast (31 Dec, Tycho): separate the candidate cells of the missing outputs' best hops.
For a missing output (site, q; buffer b = step4b) the 2 best candidate hops M4K_BUFFER_<site>_I<b> -> t (not "in" in the
output entry v3, target a local line or an R4/C4 wire; most measurement uses).  Companions of a hop h: the other output
hops of the same block (other buffers) routed in >= 90% of h's measurement uses (if none: >= 50%).
Forced builds (bases = measurement builds with h routed; never holdout builds; seeds/layouts/pins spread):
  P  "hop without its companions": every companion's net leaves its buffer over another known target (rerouted to the
     same sink); h stays.
  Q  "companions without the hop": h's net leaves buffer b over another known target; the companions stay.
     (v2, after the pilot) Qu: the new route avoids h's destination (destination undriven); Qo: any other target, chosen
     at random (the destination is then often driven by another source; spread over sources).  P moves every companion
     it can (>= 1), not all or none.
Each base gets one P and one Q fit if possible; bases alternate between "measure" and "test" (separate builds).
  outc.py select SITES OUT.json          (SITES like X25_Y4,X13_Y1,X13_Y3)
  outc.py run PLAN.json OUTDIR           (pilot.py's runner; env W = workers)"""
import sys, os, json, gzip, re, collections, random
W = "/home/kalle/claude-c10lp-workdir"
sys.path.insert(0, W + "/m9kc-run")
_a = sys.argv; sys.argv = ["x"]
import pilot                                         # chdir to c10lp-m9kc, helpers graph/bfs/records/one
sys.argv = _a
OE = json.load(gzip.open(W + "/m9kh-run/out_entry_v3.json.gz", "rt"))["hops"]
S5 = json.load(open(W + "/m9kport/step5c.json"))["sites"]
B4 = json.load(open(W + "/m9kport/step4b.json"))["codes"]
qbuf = collections.defaultdict(dict)
for k in B4:
    ly, q, b = k.split(","); qbuf[ly][int(q)] = int(b)
cert_src = set()
for l in gzip.open(W + "/m9k-run/codes/table_20dfaa0.jsonl.gz", "rt"):
    r = json.loads(l)
    if r["bits"] and not r["status"].startswith("not"): cert_src.add(r["pip"].split("->")[0])
def lab_ok(t): return t.startswith("LOCAL_INTERCONNECT") or t in cert_src


def alt_first(P, i, out, used, avoid, rnd=None):
    """Path P with the hop P[i] -> P[i+1] replaced: P[i] -> t2 -> ... -> P[-1] over known hops, t2 != P[i+1]."""
    ts = sorted(out.get(P[i], ()))
    if rnd: rnd.shuffle(ts)
    for t2 in ts:
        if t2 == P[i + 1] or t2 in used or t2 in avoid: continue
        q = pilot.bfs(t2, P[-1], out, used | avoid | set(P[:i + 1]), depth=6) if t2 != P[-1] else [t2]
        if q: return P[i + 1:], q
    return None


def select(sites, outp):
    out, inn = pilot.graph()
    R = collections.defaultdict(list)
    for f, w in pilot.records():
        bn_ = os.path.basename(f); site = "_".join(bn_.split("_")[2:4])
        if site not in sites: continue
        r = json.load(open(f)); d_ = r["design"].split(":")
        paths = {k: pilot.nodes(v) for k, v in r["paths"].items()}
        bn = r.get("build") or (f"c10_016__{d_[0]}-{d_[1]}-{d_[2]}-{d_[3]}__{r['pins']}" if d_[0] == "rom2" else None)
        if not (bn and os.path.isdir(os.path.join(w, "work", bn))): continue
        R[site].append({"f": f, "work": w, "build": bn, "design": r["design"], "pins": r["pins"], "layout": d_[1], "seed": d_[3], "paths": paths,
                        "hops": {f"{a}->{b}" for p in paths.values() for a, b in zip(p, p[1:])}})
    rnd = random.Random(1062); plan = []; chosen = []
    for site in sites:
        items = sorted({(qbuf[ly][int(m[1:])], m) for ly in ("9x512", "9x1024") for m in S5[site][ly]["missing"] if m.startswith("q")})
        for b, m in items:
            pre = f"M4K_BUFFER_{site}_N0_I{b}->"
            cands = [h for h, e in OE.items() if h.startswith(pre) and e["verdict"] != "in" and lab_ok(h.split("->")[1])]
            cands.sort(key=lambda h: -sum(1 for x in R[site] if h in x["hops"]))
            for h in cands[:2]:
                bs = [x for x in R[site] if h in x["hops"]]
                if not bs: continue
                cnt = collections.Counter(c for x in bs for c in x["hops"] if c.startswith(f"M4K_BUFFER_{site}_") and not c.startswith(pre))
                comp = sorted(c for c, n in cnt.items() if n >= 0.9 * len(bs))
                if not comp: comp = sorted(c for c, n in cnt.items() if n >= 0.5 * len(bs))     # none at 90%: those at >= 50%
                rnd.shuffle(bs); bylay = collections.defaultdict(list)
                for x in bs: bylay[(x["layout"], x["seed"])].append(x)
                pick = []
                while len(pick) < 30 and any(bylay.values()):
                    for k in list(bylay):
                        if bylay[k] and len(pick) < 30: pick.append(bylay[k].pop())
                nP = nQ = 0
                for j, x in enumerate(pick):
                    side = "measure" if j % 2 == 0 else "test"
                    nodes_all = {n for p in x["paths"].values() for n in p}
                    # P: move every companion away
                    probes = []; used = set(nodes_all); ok = True
                    for c in comp:
                        net = next((k for k, p in x["paths"].items() if any(f"{a}->{bb}" == c for a, bb in zip(p, p[1:]))), None)
                        if net is None: continue
                        P = x["paths"][net]; i = next(ii for ii in range(len(P) - 1) if f"{P[ii]}->{P[ii + 1]}" == c)
                        r = alt_first(P, i, out, used - set(P), {h.split("->")[1]})
                        if not r: continue
                        probes.append((net, r[0], r[1])); used |= set(r[1])
                    if ok and probes:
                        plan.append({"group": "OUTC", "dest": h.split("->")[1], "hop": h, "kind": "P", "side": side, "companions": comp, "missing": m,
                                     "probes": probes, "note": f"{len(probes)} companions moved", "build": x["build"], "work": x["work"], "design": x["design"],
                                     "pins": x["pins"], "layout": x["layout"], "seed": x["seed"], "route": x["f"]}); nP += 1
                    # Q: move h away
                    net = next(k for k, p in x["paths"].items() if any(f"{a}->{bb}" == h for a, bb in zip(p, p[1:])))
                    P = x["paths"][net]; i = next(ii for ii in range(len(P) - 1) if f"{P[ii]}->{P[ii + 1]}" == h)
                    for kq, av, rr in (("Qu", {h.split("->")[1]}, None), ("Qo", set(), rnd)):
                        r = alt_first(P, i, out, nodes_all - set(P), av, rr)
                        if r:
                            plan.append({"group": "OUTC", "dest": h.split("->")[1], "hop": h, "kind": kq, "side": side, "companions": comp, "missing": m,
                                         "probes": [(net, r[0], r[1])], "note": "hop moved", "build": x["build"], "work": x["work"], "design": x["design"],
                                         "pins": x["pins"], "layout": x["layout"], "seed": x["seed"], "route": x["f"]}); nQ += 1
                chosen.append({"site": site, "missing": m, "buffer": b, "hop": h, "bases": len(pick), "companions": comp, "P": nP, "Q": nQ})
                print(site, m, h.split("->")[1], "bases", len(pick), "companions", len(comp), "P", nP, "Q", nQ, flush=True)
    json.dump({"candidates": chosen, "builds": plan}, open(os.path.join(W, "m9kc-run", outp), "w"), indent=0)
    print(len(chosen), "candidate hops,", len(plan), "forced builds", collections.Counter(p["kind"] for p in plan))


if __name__ == "__main__":
    if sys.argv[1] == "select":
        sites = [s for s in S5 if any(S5[s][l]["missing"] for l in S5[s])] if sys.argv[2] == "ALL" else sys.argv[2].split(",")
        select(sites, sys.argv[3])
