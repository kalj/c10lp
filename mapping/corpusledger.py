#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Evidence per routing hop from Quartus's own corpus builds (verification plan V2, the decoder side).

For every corpus build with Quartus's routes (out/*.route.json, from its timing reports), each hop is priced with
today's switch model (lib/switchmodel.py, which also names the source: Model.why) and checked against Quartus's file:
are all the predicted cells set?  "alone": no other hop of that build claims one of those cells (a shared cell can't
show which hop owns it; rd1608, 2026-12-01).  Per absolute hop: builds agreeing / contradicting, alone or not; per
source tag: the same totals, to calibrate flow/certify.py on the corpus instead of a few designs.

Limits: this checks the cells we predict (extra cells show up as contradictions); a cell the hop needs and the model
lacks shows only in an "unknown bits" count (not yet: it needs the LE configuration of each build modelled too).
Most tables were learnt from these same builds, so agreement here is in-sample; a contradiction is real.

  corpusledger.py [--jobs J] [--limit N]     -> out/corpus_hops.json (per hop), out/corpus_keys.json (per table key:
                                              uses, positions, contradictions), a per-source summary
"""
from __future__ import annotations

import collections
import glob
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # the repo root
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping")]
OUT = os.path.join(HERE, "out")
# the corpus builds (RBF + route.json): a local copy when C10LP_CORPUS names one (e.g. ~/.cache/c10lp-corpus on the
# local SSD; out/ is on NFS), else out/
CORPUS = os.path.expanduser(os.environ.get("C10LP_CORPUS", OUT))


def work(names):
    import routes
    import switchmodel as S
    m = S.Model()
    hop, keys = {}, {}
    for path in names:
        name = os.path.basename(path)[:-len(".route.json")]
        rbf = os.path.join(CORPUS, name + ".rbf")
        if not os.path.exists(rbf):
            continue
        buf = open(rbf, "rb").read()
        try:
            hops = routes.pips(json.load(open(path)))
        except Exception:                               # noqa: BLE001  (an unreadable route file)
            continue
        priced = {}
        for u, v in hops:
            try:
                b = m.bits(u, v)
            except Exception:                           # noqa: BLE001
                b = None
            if b:
                priced[(u, v)] = (b, m.why.get((u, v)), m.whykey.get((u, v)))
        use = collections.Counter(c for b, _t, _k in priced.values() for c in set(b))
        for (u, v), (b, tag, wk) in priced.items():
            ok = all(buf[32 + f * 255 + i] >> p & 1 for f, i, p in b)
            alone = all(use[c] == 1 for c in b)
            e = hop.setdefault(f"{u}->{v}", {"tag": tag, "ok": 0, "bad": 0, "ok_alone": 0, "bad_alone": 0,
                                               "bad_in": []})
            e["ok" if ok else "bad"] += 1
            if alone:
                e["ok_alone" if ok else "bad_alone"] += 1
            if not ok and len(e["bad_in"]) < 3:
                e["bad_in"].append(name)
            # per table key (the evidence that generalises across positions): uses, positions, contradictions
            kk = f"{re.sub(r'[0-9]+$', '', str(tag).replace('+shift', ''))}#{wk}"    # as certify.keytag
            ke = keys.setdefault(kk, {"ok": 0, "bad": 0, "ok_alone": 0, "pos": set(), "bad_pos": set()})
            ke["ok" if ok else "bad"] += 1
            ke["ok_alone"] += ok and alone
            (ke["pos"] if ok else ke["bad_pos"]).add(f"{u}->{v}")
    return hop, keys


def main() -> int:
    import concurrent.futures as cf
    args = sys.argv[1:]
    jobs = int(args[args.index("--jobs") + 1]) if "--jobs" in args else 8
    files = sorted(glob.glob(os.path.join(CORPUS, "*.route.json")))
    if "--limit" in args:
        files = files[:int(args[args.index("--limit") + 1])]
    chunks = [files[i::jobs * 4] for i in range(jobs * 4)]
    allh, allk = {}, {}
    with cf.ProcessPoolExecutor(jobs) as ex:
        for part, kpart in ex.map(work, chunks):
            for k, e in kpart.items():
                a = allk.setdefault(k, {"ok": 0, "bad": 0, "ok_alone": 0, "pos": set(), "bad_pos": set()})
                for f in ("ok", "bad", "ok_alone"):
                    a[f] += e[f]
                a["pos"] |= e["pos"]
                a["bad_pos"] |= e["bad_pos"]
            for k, e in part.items():
                a = allh.setdefault(k, {"tag": e["tag"], "ok": 0, "bad": 0, "ok_alone": 0, "bad_alone": 0, "bad_in": []})
                for f in ("ok", "bad", "ok_alone", "bad_alone"):
                    a[f] += e[f]
                a["bad_in"] = (a["bad_in"] + e["bad_in"])[:3]
    json.dump(allh, open(os.path.join(OUT, "corpus_hops.json"), "w"), separators=(",", ":"))
    json.dump({k: {"bad": e["bad"], "ok_alone": e["ok_alone"]} for k, e in allh.items()          # shipped (certify.py)
               if e["bad"] or (e["ok_alone"] and str(e["tag"]).startswith(("solve", "fix")))},
              open(os.path.join(OUT, "corpus_hops_min.json"), "w"), separators=(",", ":"))
    json.dump({k: {"ok": e["ok"], "bad": e["bad"], "ok_alone": e["ok_alone"], "pos": len(e["pos"]),
                   "bad_pos": sorted(e["bad_pos"])[:5]} for k, e in allk.items()},
              open(os.path.join(OUT, "corpus_keys.json"), "w"), separators=(",", ":"))
    kt = collections.defaultdict(collections.Counter)
    for k, e in allk.items():
        t = k.split("#")[0]
        kt[t]["keys"] += 1
        kt[t]["keys ever bad"] += e["bad"] > 0
        kt[t]["keys >=5 uses, >=3 pos, 0 bad"] += e["ok"] >= 5 and len(e["pos"]) >= 3 and not e["bad"]
    for t, c in sorted(kt.items(), key=lambda x: -x[1]["keys"]):
        print(f"  keys {t:14s} {dict(c)}")
    tag = collections.defaultdict(collections.Counter)
    for e in allh.values():
        t = re.sub(r"\d+$", "", str(e["tag"]))
        if t == "table" and e["tag"]:
            n = int(re.search(r"\d+$", e["tag"])[0])
            t = "table99" if n == 99 else "table<5" if n < 5 else "table>=5"
        tag[t]["hops"] += 1
        tag[t]["uses ok"] += e["ok"]
        tag[t]["uses bad"] += e["bad"]
        tag[t]["hops ever bad"] += e["bad"] > 0
        tag[t]["hops bad alone"] += e["bad_alone"] > 0
    print(f"{len(files)} builds, {len(allh)} distinct hops")
    print(f"{'source':16s} {'hops':>7s} {'uses ok':>9s} {'uses bad':>9s} {'hops ever bad':>14s} {'bad alone':>10s}")
    for t, c in sorted(tag.items(), key=lambda x: -x[1]["hops"]):
        print(f"{t:16s} {c['hops']:7d} {c['uses ok']:9d} {c['uses bad']:9d} {c['hops ever bad']:14d} "
              f"{c['hops bad alone']:10d}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
