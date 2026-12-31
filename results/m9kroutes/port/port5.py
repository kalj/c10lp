#!/usr/bin/env python3
"""m9kport step 5 (31 Dec): site readiness for 9x512 and 9x1024.  Per site (the 56 M9K sites) and layout: can every
address pin, the clock and every output be reached over codes that PASSED a held-out test?
 address port k: some line l with (a) the port code (layout, k, l) passed on the holdout (step3.json: sweep pass, dual 0,
   decode 0 wrong) and (b) a hop into LOCAL_INTERCONNECT_<site>_I<l> whose input code passed on the holdout (inhold.json);
 clock: some line l with a passed hop LOCAL_INTERCONNECT_<site>_I<l> -> M4K_LEFT_CONTROL_INPUT_<site>_I0/I1 and a passed hop
   into that line (the BLK_CLK_BUF route has no codes here and is not counted);
 output q_a[k]: its buffer (step4b: one fixed M4K_BUFFER index per (layout, k)) has an output hop with verdict "in" in the
   pooled output entry (out_entry/entry_candidates_pooled.json.gz).
"Passed" codes are all from the m9k-holdout builds.   port5.py OUT.json"""
import json, gzip, pickle, collections, re, sys
W = "/home/kalle/claude-c10lp-workdir"
S3 = json.load(open(W + "/m9kport/step3.json"))["codes"]
IN = json.load(open(W + "/m9kport/inhold.json"))["codes"]
OUT = json.load(gzip.open(W + "/m9kh-run/out_entry_pooled.json.gz", "rt"))["hops"]
B4 = json.load(open(W + "/m9kport/step4b.json"))["codes"]
sites = sorted({r["site"] for r in pickle.load(open(W + "/m9kread/all2.pkl", "rb"))}, key=lambda s: (int(s[1:].split("_Y")[0]), int(s.split("_Y")[1])))
LAY = {"9x512": 9, "9x1024": 10}
portok = collections.defaultdict(set)
for k, v in S3.items():
    ly, p, l = k.split(",")
    if v["sweep"] == "pass" and v["dual max k/K"] == 0 and v["read as this line there"] == 0: portok[(ly, int(p))].add(int(l))
into = collections.defaultdict(set); ci = collections.defaultdict(set)
for h, v in IN.items():
    if not v["passed"]: continue
    a, b = h.split("->")
    m = re.match(r"LOCAL_INTERCONNECT_(X\d+_Y\d+)_N0_I(\d+)$", b)
    if m: into[m[1]].add(int(m[2]))
    m = re.match(r"M4K_LEFT_CONTROL_INPUT_(X\d+_Y\d+)_N0_I([01])$", b); ma = re.match(r"LOCAL_INTERCONNECT_(X\d+_Y\d+)_N0_I(\d+)$", a)
    if m and ma and ma[1] == m[1]: ci[m[1]].add(int(ma[2]))
qbuf = collections.defaultdict(dict)
for k in B4:
    ly, q, b = k.split(","); qbuf[ly][int(q)] = int(b)
outok = collections.defaultdict(set)
for h, e in OUT.items():
    if e["verdict"] == "in":
        m = re.match(r"M4K_BUFFER_(X\d+_Y\d+)_N0_I(\d+)->", h); outok[m[1]].add(int(m[2]))
tab = {}; cnt = collections.Counter()
for ly, n in LAY.items():
    for s in sites:
        miss = []
        for k in range(n):
            if not (portok[(ly, k)] & into[s]): miss.append(f"A{k}")
        if not (ci[s] & into[s]): miss.append("clock")
        width = int(ly.split("x")[0])
        for q in range(width):
            b = qbuf[ly].get(q)
            if b is None or b not in outok[s]: miss.append(f"q{q}")
        tab.setdefault(s, {})[ly] = miss; cnt[(ly, "ready" if not miss else "missing")] += 1
summary = {f"{a}: {b}": n for (a, b), n in sorted(cnt.items())}
miss_kind = collections.Counter(re.sub(r"\d+$", "", m) for s in tab for ly in tab[s] for m in tab[s][ly])
print(json.dumps(summary, indent=1)); print("missing items by kind:", dict(miss_kind))
for s in sites: print(s, {ly: (" ".join(v) if v else "ready") for ly, v in tab[s].items()})
json.dump({"_what": __doc__, "summary": summary, "missing items by kind": dict(miss_kind), "sites": tab}, open(sys.argv[1], "w"), indent=1)
