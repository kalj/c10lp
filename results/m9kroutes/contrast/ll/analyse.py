#!/usr/bin/env python3
"""m9k-contrast pilot analysis (31 Dec).  Per pilot hop h (u -> d), starting from its step-1 code (3+ cells; AND over the
measurement uses minus OR over undriven builds):
  - AND over the forced builds in which h is present in the back-annotated routes (B: another source into u; H: another
    layout) removes cells that belong to the source hop or the layout;
  - minus OR over the forced builds in which h is absent, u is driven and d is undriven (v3; v2 also took builds with d
    driven by another source, which again removed cells shared between sources: control B 86/89) removes the
    cells of the hop into u and of u itself;
  - builds in which only d is driven, by another source (A's moved clock, LL): a cell is removed only if it is set in
    >= 90% of them over >= 3 distinct sources (a layout / port cell, the H3 rule).  (v1 subtracted every cell set there;
    that removes the cell two-hot mux codes share between sources and emptied 4 control-input codes.)
Presence is read from each forced build's own back-annotation, not from what was asked.  Regular code = 1 or 2 cells.
Gate (per group, CI / LL): >= 50% of forcings honoured AND >= half the group's hops shrink to a regular code.
   analyse.py OUT.json"""
import json, os, sys, glob, collections
W = "/home/kalle/claude-c10lp-workdir"; D = os.environ.get("M9KC_OUT", W + "/c10lp-m9kc/out/m9kc_pilot"); HDR, FB = 32, 255
plan = json.load(open(os.environ.get("M9KC_PLAN", W + "/m9kc-run/plan_pilot.json"))); run = json.load(open(D + "/run.json"))
s1 = json.load(open(W + "/m9kin/contrast/step1.json"))
old = {h: [tuple(c) for c in v["cells"]] for h, v in s1["remaining"].items()}
extra = {d["dest"] for d in plan["destinations"] if d.get("extra")}
def bit(rbf, c): return (rbf[HDR + c[0] * FB + c[1]] >> c[2]) & 1
per = collections.defaultdict(lambda: {"present": [], "absent": [], "other": [], "forcings": collections.Counter()})
for x in run:
    h = x["hop"]; P = per[h]; P["group"] = x["group"]; P["dest"] = x["dest"]
    if "error" in x: P["forcings"][(x["kind"], "error")] += 1; continue
    P["forcings"][(x["kind"], "honoured" if all(x["honoured"]) else "partly" if any(x["honoured"]) else "not honoured")] += 1
    rj = json.load(open(os.path.join(D, x["name"] + ".route.json"))); rbf = open(os.path.join(D, x["name"] + ".rbf"), "rb").read()
    hops = {f"{a[0]}->{b[0]}" for p in rj["paths"].values() for a, b in zip(p, p[1:])}
    nodes = {n[0] for p in rj["paths"].values() for n in p}
    u, d = h.split("->")
    on = {c for c in old[h] if bit(rbf, c)}
    if h in hops: P["present"].append((x["kind"], on))
    elif u in nodes and d not in nodes: P["absent"].append((x["kind"], on, d in nodes, u in nodes))
    elif d in nodes:        # (v3) d driven by another source, whether or not u is also driven: H3 rule only
        src = next((f"{a[0]}" for p in rj["paths"].values() for a, b in zip(p, p[1:]) if b[0] == d), None)
        P["other"].append((x["kind"], on, src))
out, t = {}, collections.Counter()
for h, P in per.items():
    c = set(old[h]); why = {}
    for k, on in P["present"]:
        for x in c - on: why.setdefault(x, f"clear in a forced use ({k})")
        c &= on
    for k, on, dd, uu in P["absent"]:
        for x in c & on: why.setdefault(x, f"set without the hop ({k}, {'d' if dd else ''}{'u' if uu else ''} driven)")
        c -= on
    srcs = {sr for _k, _on, sr in P["other"]}
    if len(srcs) >= 3 and len(P["other"]) >= 5:
        for x in sorted(c):
            r_ = sum(1 for _k, on, _s in P["other"] if x in on) / len(P["other"])
            if r_ >= 0.9: why.setdefault(x, f"layout/port cell: set in {r_:.0%} of {len(P['other'])} builds with {len(srcs)} other sources into d"); c.discard(x)
    hon = sum(n for (k, s), n in P["forcings"].items() if s == "honoured"); tot = sum(P["forcings"].values())
    reg = 1 <= len(c) <= 2
    out[h] = {"group": P["group"], "multi-destination line": P["dest"] in extra, "old cells": sorted(old[h]), "new cells": sorted(c),
              "removed": {str(list(x)): w for x, w in why.items()}, "regular": reg, "forced uses": len(P["present"]),
              "u driven elsewhere": len(P["absent"]), "other-source builds": len(P["other"]), "other sources": len({sr for _k, _o, sr in P["other"]}), "forcings": {f"{k}/{s}": n for (k, s), n in P["forcings"].items()}, "honoured": hon, "of": tot}
    g = P["group"] + (" (multi-dest lines)" if P["dest"] in extra else "")
    t[(g, "regular" if reg else "empty" if not c else f"{len(c)} cells")] += 1
grp = collections.defaultdict(lambda: [0, 0, 0, 0])
for h, v in out.items():
    g = v["group"] + (" (multi-dest lines)" if v["multi-destination line"] else ""); a = grp[g]
    a[0] += v["honoured"]; a[1] += v["of"]; a[2] += v["regular"]; a[3] += 1
summary = {g: {"forcings honoured": f"{a[0]}/{a[1]} ({100 * a[0] / max(1, a[1]):.0f}%)", "hops regular": f"{a[2]}/{a[3]}",
               "gate": "PASS" if a[0] >= a[1] / 2 and a[2] >= a[3] / 2 else "FAIL"} for g, a in grp.items()}
print(json.dumps(summary, indent=1)); print(sorted(t.items()))
json.dump({"summary": summary, "hops": out}, open(sys.argv[1], "w"), indent=1)
