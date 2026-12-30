#!/usr/bin/env python3
"""mapping/m9kroutes.py: F2 step 1 (#106): an M9K route corpus. rom2 builds (all 56 sites x 7 layouts x N contents seeds) through
rcfforce.Project; each build's back-annotated routes saved as <name>.route.json (paths, as rcffuzz writes them) plus
the .rbf (kept in the work dir), on local disk.
  m9kroutes.py N [SEED0]   (env W workers, M9KR_OUT, M9KR_WORK) Quartus content stays local; only hop names / counts / codes derived from it leave."""
import json, os, sys
from concurrent.futures import ThreadPoolExecutor
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping", "hwtests")]
import xdev, rcfforce as F
OUT = os.environ.get("M9KR_OUT", os.path.join(HERE, "out", "m9kroutes")); ROOT = os.environ.get("M9KR_WORK", os.path.join(HERE, "out", "tmp", "rcf_m9k"))
os.makedirs(OUT, exist_ok=True); os.makedirs(ROOT, exist_ok=True)
N = int(sys.argv[1]) if len(sys.argv) > 1 else 3
S0 = int(sys.argv[2]) if len(sys.argv) > 2 else 6000
jobs = [f"rom2:{l}:X{x}_Y{y}:r{S0 + s}" for s in range(N) for x in (13, 25) for y in range(1, 29)
        for l in ("9x1024", "9x512", "36x256", "18x512", "4x2048", "2x4096", "1x8192")]
def one(d):
    name = d.replace(":", "_")
    if os.path.exists(os.path.join(OUT, name + ".route.json")):
        return "cached"
    try:
        pr = F.Project(xdev.Job("c10_016", d, (10, 10, 0), "vidor"), ROOT)
        brs = F.branches(pr.base_rcf)
        paths = {f"{sg}#{k}": [[n] for n in res] for sg, bl in brs.items() for k, (res, _d) in enumerate(bl)}
        dests = {f"{sg}#{k}": list(dst) if dst else None for sg, bl in brs.items() for k, (_r, dst) in enumerate(bl)}
        json.dump({"job": name, "design": d, "paths": paths, "dests": dests}, open(os.path.join(OUT, name + ".route.json"), "w"))
        return "ok"
    except (SystemExit, Exception) as e:  # noqa: BLE001
        return f"fail {str(e)[:80]}"
with ThreadPoolExecutor(int(os.environ.get("W", "6"))) as ex:
    res = list(ex.map(one, jobs))
import collections; print(collections.Counter(r.split()[0] for r in res), len(jobs))
