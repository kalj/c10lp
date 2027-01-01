#!/usr/bin/env python3
"""rs106-run/rvreport4.py = rc106-run/rvreport3.py + a per-words table (RV_SHALLOW).  (rvreport3:)
rc106-run/rvreport3.py RESULTS.json KEYS.json OUTDIR BASE_switch_uses.json... (run in the c10lp-rc106 worktree, with the run's RV_COMB /
RV_NARROW env): rvreport2.py (per position, per width, refusal reasons, released switches in identical designs; BASE = several earlier
switch_uses files) + "RAM pin ... is constant" as its own refusal cause + per input group (wa, ra, d, we) the source kind, from the design
regenerated through mapping/romval.ram_source with the design's seed (the same draw as romval.one).  Counts only."""
import json, re, sys, os, random, collections
sys.argv, args = sys.argv[:1], sys.argv[1:]
sys.path[:0] = ["mapping", "lib", "flow"]
import romval
sys.argv += args
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)) + "/../rnv106-run")
res, keys, outd = json.load(open(args[0])), json.load(open(args[1])), args[2]
OUT = os.path.dirname(os.path.abspath(args[0]))
rel = set(keys["heldout"]); alone = set(keys["alone"])


def name(lbl):
    t, p = lbl.split(":")
    m = re.match(r"X(\d+)Y(\d+)S(\d+)I(\d+)", p)
    return f"{t}_X{m[1]}_Y{m[2]}_N{m[3]}_I{m[4]}"


def switches(rcf):                              # as rvreport.py / rvreport2.py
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
            prev = prev if line.startswith("dest") else None
    return out


def kinds(d):                                   # regenerate the design: source kind per input group
    seed = int(d[2:]); rnd = random.Random(seed)
    [rnd.randrange(512) for _ in range(512)]
    v = romval.ram_source(d, rnd); k = {}
    for g in ("wa", "ra", "d"):
        m = re.search(rf"wire \[8:0\] {g}_u = (.*);", v)
        if not m:
            k[g] = "register"; continue
        e = m[1]; base = re.search(rf"\b({g}(?:_n|_s)?)\b", e)[1]
        k[g] = {g: "register", f"{g}_n": "next value (LUT/adder)", f"{g}_s": "sum nothing else reads"}[base] + (", one bit from pin D" if "D," in e or ", D" in e else "")
    we = re.search(r"if \((\w+)\) mem", v)[1]
    k["we"] = {"we": "register", "we_n": "next value (LUT)"}[we]
    return k


BASE = set()
for b in args[3:]:
    BASE |= set(json.load(open(b))['switch uses in identical designs'])
perd = collections.defaultdict(collections.Counter); perw = collections.defaultdict(collections.Counter); perk = collections.defaultdict(collections.Counter)
per = collections.defaultdict(collections.Counter); why = collections.Counter(); used = collections.Counter()
for d, r in sorted(res.items()):
    p = per[r["site"]]; p["designs"] += 1; q = perw[r.get("width")]; q["designs"] += 1
    e = perd[r.get("words")]; e["designs"] += 1; e["certified, identical"] += r["identical"] is True; e["certified, DIFFER"] += r["identical"] is False
    e["certified, not compared"] += bool(r["certified"]) and r["identical"] is None; e["refused"] += not r["certified"]
    q["certified"] += bool(r["certified"]); q["certified, identical"] += r["identical"] is True; q["certified, DIFFER"] += r["identical"] is False
    q["certified, not compared"] += bool(r["certified"]) and r["identical"] is None; q["refused"] += not r["certified"]
    w = r.get("why", "?")
    cp = re.search(r"RAM pin (\w+) is constant", w)
    for g, k in kinds(d).items():
        c = perk[f"{g}: {k}"]; c["designs"] += 1
        c["certified, identical" if r["identical"] is True else "certified, DIFFER" if r["identical"] is False else
          "certified, not compared" if r["certified"] else "refused, constant pin" if cp else "refused, other"] += 1
    if not r["certified"]:
        w = ("RAM pin is constant: not supported (netlist)" if cp else "nextpnr hit the 900 s safety timeout" if "safety timeout" in w else
             "nextpnr: Routing design failed (1 warning, 1 error)" if w.strip() == "1 warning, 1 error" else w.strip().splitlines()[-1][:120])
        p["refused, constant pin" if cp else "refused, other"] += 1; why[w] += 1; continue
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
summ = {"per words": {str(k): dict(v) for k, v in sorted(perd.items(), key=lambda t: t[0] or 0)}, "per width": {str(k): dict(v) for k, v in sorted(perw.items(), key=lambda t: t[0] or 0)},
        "per position": {k: dict(v) for k, v in sorted(per.items())}, "total": dict(tot), "refusal reasons": dict(why.most_common()),
        "per input group source (regenerated from the seed)": {k: dict(v) for k, v in sorted(perk.items())},
        "constant pins": dict(collections.Counter(re.search(r"RAM pin (\w+) is constant", r.get("why", ""))[1]
                                                  for r in res.values() if re.search(r"RAM pin (\w+) is constant", r.get("why", "")))),
        "released switches (1814)": {"used in >= 1 identical design": len(used), "of them alone": len(set(used) & alone),
                                     "alone total": len(alone), "not alone total": len(rel - alone),
                                     "used >= 3 times": sum(n >= 3 for n in used.values()),
                                     "first identical design in this batch (not in BASE)": len(set(used) - BASE),
                                     "first in this batch, of them alone": len((set(used) - BASE) & alone), "BASE switches": len(BASE),
                                     "BASE files": [os.path.relpath(b, os.path.dirname(os.path.abspath(outd))) for b in args[3:]]},
        "certified, not compared": [{"design": d, "site": r["site"], "honoured": r.get("honoured")}
                                    for d, r in sorted(res.items()) if r["certified"] and r["identical"] is None]}
os.makedirs(outd, exist_ok=True)
tag = os.path.basename(args[0]).replace("ramcomb_", "").replace("ramsmall_", "").replace(".json", "")
json.dump(summ, open(os.path.join(outd, f"summary_{tag}.json"), "w"), indent=1)
json.dump({"switch uses in identical designs": dict(sorted(used.items()))}, open(os.path.join(outd, f"switch_uses_{tag}.json"), "w"), indent=0)
print(json.dumps({k: v for k, v in summ.items() if k != "per position"}, indent=1))
