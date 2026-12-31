#!/usr/bin/env python3
"""RAM inputs, step B v2 (#106, Tycho 31 Dec, list research/106-ram 0db20f3 mapping/ram_force.json): forced ramp:sdpold builds.
Per build (one fresh base ramp:sdpold:SITE:SEED, seeds from 1000 up, Quartus work dir kept for the fit and removed after):
  - WE: its branch into M4K_LEFT_CONTROL_INPUT_<site>_I11 rerouted to end ... -> source -> LOCAL_INTERCONNECT_<site>_I<line> -> I11,
    through a listed WE-group switch (measures it and line -> I11), or, at X13, through a WE-group line already usable at all three rows
    (WE_EXTRA: measures line -> I11; the way into the line over known hops);
  - each data / address pin of a group (WE group: B0 D0 D1 D2 D3 D8; A0 group: A0 D4 D5 D6 D7): its branch rerouted to end
    ... -> source -> LOCAL_INTERCONNECT_<site>_I<line>, a listed switch of its group, every probe on its own line.
Greedy: each build takes, per pin, the switch with the fewest planned uses at that row and half.  Even seeds measure, odd test.
The reroute replaces only resources listed in the branch's own RCF block (not past a branch point).  All probes in one fit
(rcfforce.Project.force_batch); honoured per probe from the fresh back-annotation.
  ramforce2.py plan COLUMN ROWS NBUILDS SEED0 PLAN.json
  ramforce2.py run PLAN.json      (env W workers)"""
import collections, glob, json, os, pickle, re, resource, shutil, sys, time
from concurrent.futures import ThreadPoolExecutor
W = "/home/kalle/claude-c10lp-workdir"; C = W + "/c10lp-ram106"; R = W + "/ram106-run"; ROOT = R + "/force2"
os.chdir(C); sys.path[:0] = [C + "/lib", C + "/flow", C + "/mapping"]
import xdev, rcfforce as F
_src = open(W + "/m9kc-run/pilot.py").read(); exec(_src[_src.index("def bfs"):_src.index("def reroute")])   # bfs (unchanged)
LIST = json.load(open(R + "/ram_force.json"))["force"]
GROUP_PINS = {"WE group": ["B0", "D0", "D1", "D2", "D3", "D8"], "A0 group": ["A0", "D4", "D5", "D6", "D7"]}
WE_LINES = [16, 18, 20, 22, 25, 26, 29, 31, 33, 35, 54, 58, 62, 66, 74, 76, 79, 83]
WE_EXTRA = {13: None}                      # X13: the WE-group lines not in the list (usable at all three rows): filled in plan()

def pin_of(dest):
    node, port = dest[0], dest[1]
    if not port.startswith("PORT"): return None
    m = re.match(r"PORT([AB])ADDR\[(\d+)\]", port)
    if m: return m[1] + m[2]
    if port.startswith("PORTADATAIN"):
        k = re.search(r"\|(?:q_[ab]|ram_block\w*?)\[?(\d+)", node); return "D" + k[1] if k else None
    return {"PORTAWE": "WE"}.get(port)

def graph():
    hs = set(pickle.load(open(W + "/m9kin/contrast/allhops.pkl", "rb")))
    for f in glob.glob(C + "/out/builds/c10_016__ramp-sdpold-*.rcfroutes.json"):
        for bl in json.load(open(f))["nets"].values():
            for b in bl: hs.update(f"{a}->{c}" for a, c in zip(b["path"], b["path"][1:]))
    out = collections.defaultdict(set)
    for h in hs:
        a, b = h.split("->"); out[a].add(b)
    return out

def node(x, y, s): return f"{s[0]}_X{x + s[1]}_Y{y + s[2]}_N0_I{s[3]}"
def li(x, y, l): return f"LOCAL_INTERCONNECT_X{x}_Y{y}_N0_I{l}"

def plan(col, rows, nb, seed0, outp):
    sw = [e for e in LIST if e["column"] == col]
    listed_we_lines = {e["line"] for e in sw if e["group"] == "WE group"}
    extra = [l for l in WE_LINES if l not in listed_we_lines] if col == 13 else []
    cnt = collections.Counter(); builds = []
    for i in range(nb):
        y = rows[i % len(rows)]; seed = seed0 + i; half = seed % 2; used_lines = set(); probes = []
        # WE: listed WE-group switches and (X13) the extra lines, fewest planned uses first
        we_t = [("sw", e) for e in sw if e["group"] == "WE group"] + [("line", l) for l in extra]
        key = lambda t: (cnt[(t[0], json.dumps(t[1]), y, half)], cnt[(t[0], json.dumps(t[1]))])
        t = min(we_t, key=key); cnt[(t[0], json.dumps(t[1]), y, half)] += 1; cnt[(t[0], json.dumps(t[1]))] += 1
        ci = f"M4K_LEFT_CONTROL_INPUT_X{col}_Y{y}_N0_I11"
        if t[0] == "sw":
            e = t[1]; probes.append({"pin": "WE", "switch": f"{node(col, y, e['source'])}->{li(col, y, e['line'])}", "chain": [node(col, y, e["source"]), li(col, y, e["line"]), ci]}); used_lines.add(e["line"])
        else:
            probes.append({"pin": "WE", "switch": f"{li(col, y, t[1])}->{ci}", "chain": [li(col, y, t[1]), ci]}); used_lines.add(t[1])
        for g, pins in GROUP_PINS.items():
            for p in pins:
                c = [e for e in sw if e["group"] == g and e["line"] not in used_lines]
                if not c: continue
                e = min(c, key=lambda e: (cnt[("sw", json.dumps(e), y, half)], cnt[("sw", json.dumps(e))]))
                cnt[("sw", json.dumps(e), y, half)] += 1; cnt[("sw", json.dumps(e))] += 1; used_lines.add(e["line"])
                probes.append({"pin": p, "switch": f"{node(col, y, e['source'])}->{li(col, y, e['line'])}", "chain": [node(col, y, e["source"]), li(col, y, e["line"])]})
        builds.append({"site": f"X{col}_Y{y}", "seed": seed, "probes": probes})
    json.dump({"builds": builds}, open(outp, "w"), indent=0)
    print(len(builds), "builds,", sum(len(b["probes"]) for b in builds), "probes")

def block_has(rcf, sg, old):
    b0 = rcf.index(f"signal_name = {sg} {{"); blk = rcf[b0:rcf.index("\n}", b0) + 1]
    return "".join(f"\t{F.rcf_name(x)};\n" for x in old) in blk

def reroute2(rcf, sg, P, chain, out):
    """P's tail replaced so that it ends with chain; only resources of the branch's own block are replaced"""
    for i in range(len(P) - 2, -1, -1):
        old = P[i + 1:]
        if not block_has(rcf, sg, old): break
        a = P[i]
        if a in chain: continue
        q = bfs(a, chain[0], out, set(P[:i]) | set(chain[1:]), depth=int(os.environ.get("DEPTH", "5")))
        if q:
            new = q[1:] + chain[1:]
            if new != old: return old, new
    return None

def one(it):
    job = xdev.Job("c10_016", f"ramp:sdpold:{it['site']}:{it['seed']}", (0, 0, 0)); name = job.name
    half = "A" if it["seed"] % 2 == 0 else "B"; rec = {"site": it["site"], "seed": it["seed"], "name": name}
    if os.path.exists(f"{R}/routes/g{half}/{name}.route.json"): return dict(rec, cached=True)
    t0 = time.time(); probes = []
    try:
        pr = F.Project(job, ROOT); brs = F.branches(pr.base_rcf); tb = time.time() - t0
        bypin = {}
        for sg, bl in brs.items():
            for path, dest in bl:
                p = pin_of(dest)
                if p and path: bypin[p] = (sg, path)
        forced, plist = [], []
        for pb in it["probes"]:
            r_ = {"pin": pb["pin"], "switch": pb["switch"]}
            if pb["pin"] not in bypin: r_["error"] = "pin has no routed branch"; probes.append(r_); continue
            sg, P = bypin[pb["pin"]]
            if any(sg == f[0] for f in forced): r_["error"] = "signal already probed in this build"; probes.append(r_); continue
            if P[-len(pb["chain"]):] == pb["chain"]: r_["already"] = True; probes.append(r_); continue
            r = reroute2(pr.base_rcf, sg, P, pb["chain"], OUT)
            if not r: r_["error"] = "no known path to the switch"; probes.append(r_); continue
            r_["old"], r_["new"] = r; forced.append((sg, r[0], r[1])); plist.append(r_); probes.append(r_)
        if forced:
            fits, rbf = pr.force_batch(forced, want_rbf=True); routes = getattr(pr, "last_routes", None)
            for r_, (ok, m) in zip(plist, fits): r_["honoured"] = bool(ok); r_["msg"] = m
        else:
            rbf, routes = pr.base_rbf, {s: [(b[0], b[1]) for b in bl] for s, bl in brs.items()}
        rec["base seconds"] = round(tb)
        if rbf and routes:
            open(f"{ROOT}/{name}.rbf", "wb").write(rbf)
            paths = {f"{sg}#{k}": [[n_] for n_ in r_[0]] for sg, bl in routes.items() for k, r_ in enumerate(bl)}
            os.makedirs(f"{R}/routes/g{half}", exist_ok=True)
            json.dump({"design": f"ramp:sdpold:{it['site']}:{it['seed']}", "build": name, "paths": paths, "probes": probes},
                      open(f"{R}/routes/g{half}/{name}.route.json", "w"))
        else:
            rec["error"] = "no bitstream / routes"
    except (SystemExit, Exception) as e:  # noqa: BLE001
        rec["error"] = f"{type(e).__name__}: {str(e)[:200]}"
    finally:
        shutil.rmtree(os.path.join(ROOT, "work", name), ignore_errors=True)
    rec["probes"] = probes; rec["seconds"] = round(time.time() - t0)
    rec["peak RSS of children so far (MB)"] = round(resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss / 1024)
    return rec

if __name__ == "__main__":
    if sys.argv[1] == "plan":
        plan(int(sys.argv[2]), [int(y) for y in sys.argv[3].split(",")], int(sys.argv[4]), int(sys.argv[5]), sys.argv[6])
    elif sys.argv[1] == "run":
        plan_ = json.load(open(sys.argv[2]))["builds"]; os.makedirs(ROOT + "/work", exist_ok=True)
        OUT = graph(); t0 = time.time(); n = collections.Counter()
        with ThreadPoolExecutor(int(os.environ.get("W", "8"))) as ex, open(sys.argv[2][:-5] + ".run.jsonl", "a") as fo:
            for r in ex.map(one, plan_):
                fo.write(json.dumps(r) + "\n"); fo.flush()
                for p in r.get("probes", []):
                    n["error: " + p["error"] if "error" in p else "already" if p.get("already") else "kept" if p.get("honoured") else "not kept"] += 1
                if "error" in r: n["build error"] += 1
                print(time.strftime("%T"), len(plan_), dict(n), flush=True)
                if os.path.exists(R + "/STOP"): break
        print("done in", round(time.time() - t0), "s")
