#!/usr/bin/env python3
"""m9k-contrast (#106) pilot: forced builds that separate the cells of the remaining oversized M9K input codes.

Bases: copies of the kept Quartus work dirs of the 17,248 measurement builds (c10lp-m9k / c10lp-m9kp; never the
m9k-holdout builds), varied in contents seed and layout.  One forced fit per build (rcfforce.Project.force_batch, RCF,
honoured = the forced resources reappear in a fresh back-annotation).  Hop existence: known = routed in any build record
(exists_hops.json.gz + the M9K builds); "untried" candidates come from the same line index at other rows (an existence
test; a refusal is recorded, not counted as a failed forcing of a legal hop).

Destinations (from m9kin/contrast/step1.json "remaining by destination"):
  CI = control input d, remaining hop u -> d (u a block-column local line, z -> u before it in the clock net)
    A  "source line elsewhere": an address/data net of the same block is made to end on u (through z if reachable,
       else another known source into u); the clock moves to another line u2 -> d.  Both in one fit.
    B  "other source into u": the clock keeps u -> d but arrives through z' != z.
  LL = local line d, remaining hop s -> d: the net through d arrives from s' != s instead.
  H  "source held, layout varied": in a base of a layout where h was never used, the net through d is moved onto h.

  pilot.py select OUT.json        choose the 20 destinations and their forced builds
  pilot.py run PLAN.json OUTDIR   build them (env W = workers)
"""
import collections, glob, gzip, json, os, pickle, random, re, shutil, sys, time
from concurrent.futures import ThreadPoolExecutor
W = "/home/kalle/claude-c10lp-workdir"; C = W + "/c10lp-m9kc"; os.chdir(C)
sys.path[:0] = [C + "/lib", C + "/flow", C + "/mapping"]
SRC = [(W + "/c10lp-m9k/out/m9kroutes2", W + "/c10lp-m9k/out/tmp/rcf_m9k2"), (W + "/c10lp-m9kp/out/m9kroutes2p", W + "/c10lp-m9kp/out/tmp/rcf_m9kp")]
ROOT = C + "/out/tmp/rcf_m9kc"
LAST = {}
NODE = re.compile(r"^(\w+?)_X(\d+)_Y(\d+)_N(\d+)_I(\d+)$")


def nodes(p): return [n[0] if isinstance(n, list) else n for n in p]


def graph():
    hs = pickle.load(open(W + "/m9kin/contrast/allhops.pkl", "rb"))
    out, inn = collections.defaultdict(set), collections.defaultdict(set)
    for h in hs:
        a, b = h.split("->"); out[a].add(b); inn[b].add(a)
    return out, inn


def analog_sources(d, inn, k=6):
    """Untried sources into d: sources into the same line index at other rows of the same column, moved by the row offset."""
    t, x, y, s, i = NODE.match(d).groups(); out = collections.Counter()
    for yy in range(1, 29):
        if yy == int(y): continue
        for a in inn.get(f"{t}_X{x}_Y{yy}_N{s}_I{i}", ()):
            m = NODE.match(a)
            if not m: continue
            ny = int(m[3]) - yy + int(y)
            if 0 <= ny <= 29: out[f"{m[1]}_X{m[2]}_Y{ny}_N{m[4]}_I{m[5]}"] += 1
    return [a for a, _ in out.most_common() if a not in inn.get(d, ())][:k]


def bfs(start, goal, out, avoid, depth=3):
    """Shortest known-hop path start .. goal with at most `depth` nodes between, not through `avoid`."""
    prev, fr = {start: None}, [start]
    for _ in range(depth + 1):
        nf = []
        for a in fr:
            for b in out.get(a, ()):
                if b in prev or (b in avoid and b != goal): continue
                prev[b] = a
                if b == goal:
                    p = [b]
                    while prev[p[-1]] is not None: p.append(prev[p[-1]])
                    return p[::-1]
                nf.append(b)
        fr = nf
    return None


def reroute(P, chain, out, avoid, keep_min=1):
    """P (a branch's nodes) with its tail replaced so that it runs ... -> chain[0] -> ... -> chain[-1]; chain[-1] must be
    P's last node or the new end.  Returns (old, new) for force_batch, or None."""
    for i in range(len(P) - 2, keep_min - 2, -1):
        if i < 0: break
        a = P[i]
        if a in chain: continue
        q = bfs(a, chain[0], out, avoid | set(P[:i]) | set(chain[1:]))
        if q:
            new = q[1:] + chain[1:]
            old = P[i + 1:]
            if old and new != old: return old, new
    return None


def records():
    """All measurement route records: (route.json path, work root, record)."""
    for d, w in SRC:
        for f in sorted(glob.glob(d + "/*.route.json")):
            yield f, w


def select(outp):
    out, inn = graph()
    s = json.load(open(W + "/m9kin/contrast/step1.json"))
    G = s["remaining by destination"]
    sites = {g["site"] for g in G.values()}
    # route records of those sites: hops, nets, layout, seed
    R = collections.defaultdict(list)
    for f, w in records():
        site = os.path.basename(f).split("_")[2] + "_" + os.path.basename(f).split("_")[3]
        if site not in sites: continue
        r = json.load(open(f)); _, lay, st, seed = r["design"].split(":")[:4]
        paths = {k: nodes(v) for k, v in r["paths"].items()}
        hops = {f"{a}->{b}" for p in paths.values() for a, b in zip(p, p[1:])}
        d_ = r["design"].split(":")
        bn = r.get("build") or (f"c10_016__{d_[0]}-{d_[1]}-{d_[2]}-{d_[3]}__{r['pins']}" if d_[0] == "rom2" else None)
        R[st].append({"f": f, "work": w, "job": r["job"] if "job" in r else None, "build": bn, "design": r["design"], "pins": r["pins"],
                      "layout": lay, "seed": seed, "paths": paths, "dests": r.get("dests", {}), "hops": hops})
    rnd = random.Random(1060)
    ci = sorted([d for d, g in G.items() if g["kind"].startswith("M4K")], key=lambda d: -G[d]["builds driving it"])
    ll = sorted([d for d, g in G.items() if not g["kind"].startswith("M4K")], key=lambda d: -G[d]["builds driving it"])
    EXTRA = os.environ.get("EXTRA")                       # (31 Dec, Tycho) the control-input lines that also end other nets
    if EXTRA:
        xh = set(json.load(open(EXTRA)))
        ci = [d for d in ci if any(h in xh for h in G[d]["remaining hops"])]; ll = []
    plan, chosen = [], []
    def bases_with(site, h):
        return [b for b in R[site] if h in b["hops"] and (b["build"] and os.path.isdir(os.path.join(b["work"], "work", b["build"])))]
    if os.environ.get("ONLY_LL"):                         # (31 Dec) full run of the local-line group after the pilot gate
        done = set(json.load(open(os.environ["ONLY_LL"])))
        ci = []; ll = [d for d in ll if d not in done]
    for grp, lst, want in (("CI", ci, 99 if EXTRA else 12), ("LL", ll, 999 if os.environ.get("ONLY_LL") else 8)):
        n = 0
        for d in lst:
            if n >= want: break
            g = G[d]; site = g["site"]; hs = g["remaining hops"]
            h = next((x for x in hs if x in xh), None) if EXTRA else max(hs, key=lambda x: len(bases_with(site, x)))
            bs = bases_with(site, h)
            if len(bs) < (1 if EXTRA else 4): continue
            # bases: 8, spread over layouts and seeds
            bylay = collections.defaultdict(list)
            for b in bs: bylay[b["layout"]].append(b)
            pick = []
            while len(pick) < 8 and any(bylay.values()):
                for l in list(bylay):
                    if bylay[l] and len(pick) < 8: pick.append(bylay[l].pop(rnd.randrange(len(bylay[l]))))
            src, dst = h.split("->")
            items = []
            for b in pick:
                net = next(k for k, p in b["paths"].items() if any(f"{x}->{y}" == h for x, y in zip(p, p[1:])))
                P = b["paths"][net]; used = {n for k, p in b["paths"].items() if k != net for n in p}
                if grp == "CI":
                    u, z = src, P[P.index(src) - 1] if P.index(src) > 0 else None
                    # B: other sources into u (known first, then untried analogs)
                    zs = [a for a in inn.get(u, ()) if a != z][:3] + analog_sources(u, inn)
                    for z2 in zs[:3]:
                        r = reroute(P[:P.index(dst) + 1], [z2, u, dst], out, used)
                        if r: items.append({"base": b, "kind": "B", "probes": [(net, r[0], r[1])], "note": f"{z2} -> {u}" + ("" if z2 in inn.get(u, ()) else " (untried)")})
                    # A: an address/data net of the block ends on u; the clock moves to u2 -> d
                    x, y = NODE.match(dst).group(2), NODE.match(dst).group(3)
                    adn = [k for k, p in b["paths"].items() if k != net and p and re.match(rf"LOCAL_INTERCONNECT_X{x}_Y{y}_N0_I\d+$", p[-1])
                           and "PORT" in str(b["dests"].get(k)) ]
                    u2s = [a for a in inn.get(dst, ()) if a != u]
                    rnd.shuffle(u2s); rnd.shuffle(adn); nA = 0
                    for k in adn:
                        if nA >= 2: break
                        for u2 in u2s[:6]:
                            z2s = sorted(inn.get(u2, ()))
                            rc = next((rr for z2 in z2s if (rr := reroute(P[:P.index(dst) + 1], [z2, u2, dst], out, used | {u, z} - {None}))), None)
                            if not rc: continue
                            Q = b["paths"][k]; used2 = (used - set(Q)) | set(rc[1]) | set(P[:P.index(src) - 1])
                            ra = (reroute(Q, [z, u], out, used2) if z else None) or next((rr for p in sorted(inn.get(u, ())) if p != z
                                                                                         and (rr := reroute(Q, [p, u], out, used2))), None)
                            if ra:
                                items.append({"base": b, "kind": "A", "probes": [(net, rc[0], rc[1]), (k, ra[0], ra[1])], "note": f"{k} ends on {u}; clock via {u2}"})
                                nA += 1; break
                else:
                    ss = [a for a in inn.get(dst, ()) if a != src]
                    rnd.shuffle(ss); ss = ss[:3] + analog_sources(dst, inn)
                    for s2 in ss[:4]:
                        end = P.index(dst)
                        r = reroute(P[:end + 1], [s2, dst], out, used)
                        if r:
                            old, new = r[0] + P[end + 1:], r[1] + P[end + 1:]
                            items.append({"base": b, "kind": "LL", "probes": [(net, old, new)], "note": f"{s2} -> {dst}" + ("" if s2 in inn.get(dst, ()) else " (untried)")})
            # H: source held, another layout: bases of the site where d is driven by another source and h never used
            lays = {b["layout"] for b in bs}
            oth = [b for b in R[site] if b["layout"] not in lays and dst in {n for p in b["paths"].values() for n in p[1:]} and h not in b["hops"]
                   and (b["build"] and os.path.isdir(os.path.join(b["work"], "work", b["build"])))]
            rnd.shuffle(oth); nh = 0
            for b in oth:
                if nh >= 4: break
                net = next(k for k, p in b["paths"].items() if dst in p[1:]); P = b["paths"][net]; end = P.index(dst)
                used = {n for k, p in b["paths"].items() if k != net for n in p}
                r = reroute(P[:end + 1], [src, dst], out, used)
                if r: items.append({"base": b, "kind": "H", "probes": [(net, r[0] + P[end + 1:], r[1] + P[end + 1:])], "note": f"{h} in layout {b['layout']}"}); nh += 1
            kinds = collections.Counter(i["kind"] for i in items)
            if grp == "LL" and kinds["LL"] < 3: continue
            if grp == "CI" and kinds["A"] + kinds["B"] < 3 and not EXTRA: continue
            n += 1; chosen.append({"group": grp, "dest": d, "site": site, "hop": h, "bases": len(pick), "layouts": sorted(lays), "forcings": dict(kinds)})
            for it in items:
                b = it.pop("base")
                plan.append({"group": grp, "dest": d, "hop": h, **it, "build": b["build"], "work": b["work"], "design": b["design"], "pins": b["pins"],
                             "layout": b["layout"], "seed": b["seed"], "route": b["f"]})
    json.dump({"destinations": chosen, "builds": plan}, open(outp, "w"), indent=0)
    print(len(chosen), "destinations", collections.Counter(c["group"] for c in chosen), "|", len(plan), "forced builds",
          collections.Counter((p["group"], p["kind"]) for p in plan))


def one(job):
    """All forced builds of one base, sequentially in one copied work dir."""
    import rcfforce as F, xdev
    base = job[0]; res = []
    if not getattr(F, "_wrapped", False):                # (31 Dec, Tycho) keep each fit's error ids
        _run = F.run
        def run_(work, *a, **k):
            rc, out = _run(work, *a, **k); LAST[work] = re.findall(r"Error \((\d+)\)", out); return rc, out
        F.run = run_; F._wrapped = True
    src = os.path.join(base["work"], "work", base["build"]); dst = os.path.join(ROOT, "work", base["build"])
    if not os.path.isdir(dst):
        shutil.copytree(src, dst, symlinks=False, copy_function=shutil.copy2)
    try:
        pr = F.Project(xdev.Job("c10_016", base["design"], (10, 10, 0), base["pins"]), ROOT)
    except (SystemExit, Exception) as e:  # noqa: BLE001
        return [{**{k: it[k] for k in ("group", "dest", "hop", "kind", "note", "build")}, "error": f"base: {str(e)[:120]}"} for it in job]
    for it in job:
        name = f"{it['build']}__{it['kind']}{it['idx']}"
        rec = {k: it[k] for k in ("group", "dest", "hop", "kind", "note", "build", "layout", "seed")}; rec["name"] = name
        if os.path.exists(os.path.join(OUTD, name + ".route.json")):
            res.append({**rec, "cached": True}); continue
        t0 = time.time()
        try:
            fits, rbf = pr.force_batch([(p[0].rsplit("#", 1)[0], p[1], p[2]) for p in it["probes"]], want_rbf=True)   # route.json keys are "signal#branch"
        except (SystemExit, Exception) as e:  # noqa: BLE001
            res.append({**rec, "error": f"fit: {str(e)[:160]}", "seconds": round(time.time() - t0)}); continue
        rec.update({"honoured": [bool(ok) for ok, _m in fits], "msg": [m for _ok, m in fits], "seconds": round(time.time() - t0),
                    "quartus error ids": sorted(set(LAST.get(pr.work, [])))})
        if rbf and getattr(pr, "last_routes", None):
            open(os.path.join(OUTD, name + ".rbf"), "wb").write(rbf)
            paths = {f"{sg}#{k}": [[n] for n in r_] for sg, bl in pr.last_routes.items() for k, (r_, _d) in enumerate(bl)}
            json.dump({"job": name, "base": it["build"], "design": it["design"], "pins": it["pins"], "paths": paths, "probes": it["probes"],
                       "forced": rec["honoured"], "forced_msg": rec["msg"], **{k: it[k] for k in ("group", "dest", "hop", "kind", "note")}},
                      open(os.path.join(OUTD, name + ".route.json"), "w"))
        else:
            rec["error"] = rec.get("error") or "no bitstream / routes"
        res.append(rec)
    return res


if __name__ == "__main__":
    if sys.argv[1] == "select":
        select(sys.argv[2])
    elif sys.argv[1] == "run":
        plan = json.load(open(sys.argv[2]))["builds"]; OUTD = sys.argv[3]; os.makedirs(OUTD, exist_ok=True); os.makedirs(ROOT + "/work", exist_ok=True)
        by = collections.defaultdict(list)
        for i, p in enumerate(plan): p["idx"] = i; by[p["build"]].append(p)
        jobs = list(by.values()); random.Random(7).shuffle(jobs)
        t0 = time.time(); allr = []
        with ThreadPoolExecutor(int(os.environ.get("W", "8"))) as ex:
            for r in ex.map(one, jobs):
                allr += r
                print(time.strftime("%T"), len(allr), "/", len(plan), "builds;", collections.Counter("error" if "error" in x else "honoured" if all(x.get("honoured", [])) else "not honoured" for x in allr), flush=True)
        json.dump(allr, open(os.path.join(OUTD, "run.json"), "w"), indent=0)
        print("done in", round(time.time() - t0), "s")
