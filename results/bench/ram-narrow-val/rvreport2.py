#!/usr/bin/env python3
"""rnv106-run/rvreport2.py RESULTS.json KEYS.json OUTDIR [BASE_switch_uses.json]: rvreport.py + per width, and the released switches
whose first identical design is in this batch (not in BASE, batch 1).  (rvreport.py:) RAM validation batch summary (#106): per position certified /
identical / differ / not compared / refused, refusal reasons grouped, and which released switches (KEYS heldout, split by "alone")
appear in the RCF of identical designs.  Counts only."""
import json, re, sys, os, collections
res, keys, outd = json.load(open(sys.argv[1])), json.load(open(sys.argv[2])), sys.argv[3]
OUT = os.path.dirname(os.path.abspath(sys.argv[1]))
rel = set(keys["heldout"]); alone = set(keys["alone"])


def name(lbl):                                  # LOCAL_INTERCONNECT:X25Y10S0I1 -> LOCAL_INTERCONNECT_X25_Y10_N0_I1
    t, p = lbl.split(":")
    m = re.match(r"X(\d+)Y(\d+)S(\d+)I(\d+)", p)
    return f"{t}_X{m[1]}_Y{m[2]}_N{m[3]}_I{m[4]}"


def switches(rcf):
    out, prev, labels = set(), None, {}
    for line in open(rcf):
        line = line.strip()
        if line.startswith("signal_name"):
            prev = None
        elif line.startswith("label ="):
            n = name(line.split(",")[1].strip(" ;"))
            labels[line.split("=")[1].split(",")[0].strip()] = n
            if prev:
                out.add(f"{prev}->{n}")
            prev = n
        elif line.startswith("branch_point"):
            prev = labels.get(line.split("=")[1].strip(" ;"))
        elif line.startswith("dest") or line == "":
            if line.startswith("dest") and prev and "route_port" not in line:
                m = re.search(r"dest = \( .*, (\w+)(?:\[\d+\])? \)", line)
            prev = prev if line.startswith("dest") else None
    return out


BASE = set(json.load(open(sys.argv[4]))['switch uses in identical designs']) if len(sys.argv) > 4 else set()
perw = collections.defaultdict(collections.Counter)
per = collections.defaultdict(collections.Counter); why = collections.Counter(); used = collections.Counter(); seen_in = collections.Counter()
for d, r in sorted(res.items()):
    p = per[r["site"]]; p["designs"] += 1; q = perw[r.get("width")]; q["designs"] += 1
    q["certified"] += bool(r["certified"]); q["certified, identical"] += r["identical"] is True; q["certified, DIFFER"] += r["identical"] is False
    q["certified, not compared"] += bool(r["certified"]) and r["identical"] is None; q["refused"] += not r["certified"]
    if r.get("honoured") and r["identical"] is not None and r["honoured"][0] != r["honoured"][1]:
        p["compared although not every branch honoured"] += 1
    if not r["certified"]:
        w = r.get("why", "?")
        w = ("nextpnr hit the 900 s safety timeout" if "safety timeout" in w else
             "nextpnr: Routing design failed (1 warning, 1 error)" if w.strip() == "1 warning, 1 error" else w.strip().splitlines()[-1][:120])
        p["refused (not certified)"] += 1; why[w] += 1; continue
    p["certified"] += 1
    if r["identical"] is True:
        p["certified, identical"] += 1
        h = r.get("honoured")
        if h and h[0] != h[1]:
            p["identical but not every branch honoured"] += 1
        rcf = os.path.join(OUT, f"ypnr_{d}.rcf")
        if os.path.exists(rcf):
            s = switches(rcf) & rel
            used.update(s); p["identical designs using >= 1 released switch"] += bool(s)
        else:
            p["identical, no rcf found"] += 1
    elif r["identical"] is False:
        p["certified, DIFFER"] += 1
    else:
        p["certified, not compared"] += 1
tot = collections.Counter()
for p in per.values():
    tot.update(p)
summ = {"per width": {str(k): dict(v) for k, v in sorted(perw.items(), key=lambda t: t[0] or 0)}, "per position": {k: dict(v) for k, v in sorted(per.items())}, "total": dict(tot), "refusal reasons": dict(why.most_common()),
        "released switches (1814)": {"used in >= 1 identical design": len(used), "of them alone": len(set(used) & alone),
                                     "alone total": len(alone), "not alone total": len(rel - alone),
                                     "used >= 3 times": sum(n >= 3 for n in used.values()),
                                     "alone used >= 3 times": sum(n >= 3 for s, n in used.items() if s in alone),
                                     "first identical design in this batch (not in BASE)": len(set(used) - BASE),
                                     "first in this batch, of them alone": len((set(used) - BASE) & alone), "BASE switches": len(BASE)},
        "certified, not compared": [{"design": d, "site": r["site"], "honoured": r.get("honoured"),
                                     "why": "bits differ; not every branch honoured (cell lists local)"}
                                    for d, r in sorted(res.items()) if r["certified"] and r["identical"] is None]}
os.makedirs(outd, exist_ok=True)
json.dump(summ, open(os.path.join(outd, "summary.json"), "w"), indent=1)
json.dump({"switch uses in identical designs": dict(sorted(used.items()))}, open(os.path.join(outd, "switch_uses.json"), "w"), indent=0)
print(json.dumps(summ, indent=1))
