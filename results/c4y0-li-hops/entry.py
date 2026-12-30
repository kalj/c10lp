#!/usr/bin/env python3
"""entry_candidates.json.gz (#74/#84, 31 Dec): per C4_X*_Y0 -> LOCAL_INTERCONNECT_X*_Y1 hop its final class code (absolute
cells, corpus_check2.py: two-site rule), corpus uses, sweep and dual verdicts, sites in the class, and "in" or the reason
it is out.  Out, first matching reason: Kepler's findings (checks/far74/findings/lihop_20261230.json, checks/74 a3e21da)
unless his comment 8236410784 settles the hop (the I3 -> I23, dx 1, x mod 8 = 3 class: code now the 2 cells); fewer than
10 probe uses (no code tested); no class code; fewer than 3 corpus uses; sweep flag; dual k > 0 on any live cell."""
import json, gzip, subprocess, collections, sys
W = "/home/kalle/claude-c10lp-workdir"
K = json.loads(subprocess.run(["git", "-C", W + "/c10lp", "show", "a3e21da:checks/far74/findings/lihop_20261230.json"], capture_output=True, text=True, check=True).stdout)
SETTLED = {"C4_X2_Y0_N0_I3->LOCAL_INTERCONNECT_X3_Y1_N0_I23", "C4_X26_Y0_N0_I3->LOCAL_INTERCONNECT_X27_Y1_N0_I23"}
kep = collections.defaultdict(list)
for sec, v in K.items():
    if sec.startswith("_") or not isinstance(v, dict): continue
    for h in v: kep[h].append(sec)
allh = json.load(open(W + "/lihop/lihop_codes_own.json"))["hops"]
T = json.load(open(sys.argv[1]))["tests"]
out, why = {}, collections.Counter()
for h in sorted(allh):
    t = T.get(h); e = {"probe uses": allh[h]["uses"]}
    if t:
        e.update({"class code": t["cells"], "class sites": t.get("class sites"), "corpus uses": t["uses"], "uses with all cells set": t["uses all cells set"],
                  "sweep": t["sweep"], "dual max k/K": t["dual max k/K"], "K": t["K"], "dual bucket": t["dual bucket"]})
    if h in kep and h not in SETTLED: r = "Kepler: " + "; ".join(kep[h])
    elif allh[h]["uses"] < 10: r = "fewer than 10 probe uses (code not tested)"
    elif not t: r = "no class code"
    elif t["uses"] < 3: r = "fewer than 3 corpus uses"
    elif t["sweep"] != "pass": r = "sweep flag"
    elif t["dual max k/K"] is None or t["dual max k/K"] > 0: r = "dual: a code cell set where the destination is undriven"
    else: r = None
    e["verdict"] = "in" if r is None else "out"
    if r: e["reason"] = r
    if h in SETTLED: e["note"] = "in Kepler's findings; settled by #74 comment 8236410784 (class code = the 2 cells)"
    out[h] = e; why[r or "in"] += 1
json.dump({"_what": __doc__, "counts": dict(why), "kepler distinct hops": len(kep), "hops": out}, gzip.open(sys.argv[2], "wt"), indent=0)
print(len(kep), "Kepler hops;", dict(why))
