#!/usr/bin/env python3
"""mapping/m9kroutes2.py: F2 step 1 (#106): a more varied M9K route corpus than mapping/m9kroutes.py.
Same rom2 builds (all 56 sites x 7 layouts), but every build also moves the design's five pins (A, B, C, D, Q) to a random
set of package pins, drawn from the build's seed out of the pins mapping/iomux.py found honoured (minus the Vidor's own
five, as rcffuzz does).  Moving Q pulls the output parity tree, and so the M9K's output hops, to other sides of the block;
moving A / B moves the address counter, and so the hops into the block's control inputs.  m9kroutes.py's builds keep
the pins fixed and vary only the contents: 1,982 of their 2,779 block-output hops occur in fewer than 5 builds.

Draw k (k = 0 .. N-1) at a site / layout uses contents seed r<S0 + k> and the pin set drawn from Random("S0+k:layout:site").
The pin set is part of the build's name ("vidor+A-..,B-..,..."), so these builds never share a cache entry with the
fixed-pin ones.  Each build's back-annotated routes go to <name>.route.json (paths and dests as m9kroutes.py writes them,
plus "pins"); the .rbf stays in the work dir (codes are measured from it).  Quartus content stays on local disk: only
hop names / counts / codes derived from it leave.

  m9kroutes2.py N [S0] [--sites X13_Y1,X25_Y7,...] [--placed]   (--placed: xdev rom2p, counter placed from the seed)
  env: W workers (6), M9KR_OUT (out/m9kroutes2), M9KR_WORK (out/tmp/rcf_m9k2),
       M9KR_PINS (out/iomux_all.json: mapping/iomux.py's output; honoured, non-control records give the pin pool)
  m9kroutes2.py --count [DIR]   per-site hop use counts over DIR's route.json files (stdout, JSON; no bits)"""
import collections, json, os, random, sys
from concurrent.futures import ThreadPoolExecutor
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping", "hwtests")]
OUT = os.environ.get("M9KR_OUT", os.path.join(HERE, "out", "m9kroutes2"))
ROOT = os.environ.get("M9KR_WORK", os.path.join(HERE, "out", "tmp", "rcf_m9k2"))
LAYOUTS = ("9x1024", "9x512", "36x256", "18x512", "4x2048", "2x4096", "1x8192")
SITES = [f"X{x}_Y{y}" for x in (13, 25) for y in range(1, 29)]


def pin_pool():
    import xdev
    d = json.load(open(os.environ.get("M9KR_PINS", os.path.join(HERE, "out", "iomux_all.json"))))
    taken = set(xdev.VIDOR_PINS.values())
    return sorted({r["pin"] for r in d.values() if r.get("honoured") and not r.get("control") and r["pin"] not in taken})


def jobs(n, s0, sites, pool, placed=False):
    """placed (--placed, #106 phase 2): xdev's rom2p design instead of rom2: the address counter and its enable LUT in
    LABs drawn from the same seed around the site (the pin draw is the same as for rom2)"""
    out = []
    for k in range(n):
        for site in sites:
            for lay in LAYOUTS:
                rnd = random.Random(f"{s0 + k}:{lay}:{site}")
                pins = "vidor+" + ",".join(f"{sig}-{p}" for sig, p in zip("ABCDQ", rnd.sample(pool, 5)))
                out.append((f"rom2p:{lay}:{site}:r{s0 + k}:{s0 + k}" if placed else f"rom2:{lay}:{site}:r{s0 + k}", pins))
    return out


def one(job):
    import xdev, rcfforce as F
    d, pins = job
    name = (d + "_" + pins).replace(":", "_").replace(",", "_")
    if os.path.exists(os.path.join(OUT, name + ".route.json")):
        return "cached"
    try:
        job_ = xdev.Job("c10_016", d, (10, 10, 0), pins)
        pr = F.Project(job_, ROOT)
        brs = F.branches(pr.base_rcf)
        paths = {f"{sg}#{k}": [[n] for n in res] for sg, bl in brs.items() for k, (res, _d) in enumerate(bl)}
        dests = {f"{sg}#{k}": list(dst) if dst else None for sg, bl in brs.items() for k, (_r, dst) in enumerate(bl)}
        json.dump({"job": name, "build": job_.name, "design": d, "pins": pins, "paths": paths, "dests": dests},
                  open(os.path.join(OUT, name + ".route.json"), "w"))
        return "ok"
    except (SystemExit, Exception) as e:  # noqa: BLE001
        return f"fail {str(e)[:80]}"


def is_block(u, v):
    """A block hop: out of the M9K's output buffer, into its control inputs, or (since rom2p) into the local interconnect
    of an M9K column (X13 / X25): the address and data inputs arrive there"""
    return u.startswith("M4K_BUFFER") or v.startswith("M4K_") or v.startswith(("LOCAL_INTERCONNECT_X13_", "LOCAL_INTERCONNECT_X25_"))


def count(dirs):
    """Per site: block hop -> number of builds that route it (each build counted once per hop)."""
    per = collections.defaultdict(collections.Counter)
    nb = collections.Counter()
    for dr in dirs:
        for f in sorted(os.listdir(dr)):
            if not f.endswith(".route.json"):
                continue
            r = json.load(open(os.path.join(dr, f)))
            site = r["design"].split(":")[2]
            nb[site] += 1
            hops = set()
            for path in r["paths"].values():
                ns = [p[0] for p in path]
                hops |= {f"{u}->{v}" for u, v in zip(ns, ns[1:]) if is_block(u, v)}
            per[site].update(hops)
    return {s: {"builds": nb[s], "hops": dict(per[s].most_common())} for s in sorted(per)}


if __name__ == "__main__":
    a = sys.argv[1:]
    if a and a[0] == "--count":
        json.dump(count(a[1:] or [OUT]), sys.stdout, indent=0)
        sys.exit(0)
    sites = SITES
    if "--sites" in a:
        i = a.index("--sites")
        sites = a[i + 1].split(",")
        del a[i:i + 2]
    placed = "--placed" in a
    if placed:
        a.remove("--placed")
    n = int(a[0]) if a else 3
    s0 = int(a[1]) if len(a) > 1 else 7000
    os.makedirs(OUT, exist_ok=True)
    os.makedirs(ROOT, exist_ok=True)
    js = jobs(n, s0, sites, pin_pool(), placed)
    with ThreadPoolExecutor(int(os.environ.get("W", "6"))) as ex:
        res = list(ex.map(one, js))
    print(collections.Counter(r.split()[0] for r in res), len(js))
    for r in sorted({r for r in res if r.startswith("fail")})[:10]:
        print(" ", r)
