#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Chip-wide coverage of the LAB routing switches by the verified database, as STATUS reports it (issue #35).

Walks every LAB's routing switches (the strict walk of strictgap: nextpnr's tile_pips per LAB) and asks certify's
Strict.status for each, with C10LP_GOALD=1 so solved class codes count (out/measured_classsolve_accepted.json):
  - verified without solved codes: measured / rules (goal C's tables);
  - solved, two data sources agree: accepted from Quartus's corpus and from fuzz builds (mergesolved.py's sources);
  - solved, one machine (provisional);
  - unverified: certify refuses it.
"Two tests" = the first two.  Prints counts and percentages; writes out/coverage.json.

  coverage.py
"""
from __future__ import annotations

import collections
import json
import os
import resource
import sys

os.environ["C10LP_GOALD"] = "1"
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("mapping", "lib", "flow", "nextpnr")]
OUT = os.path.join(HERE, "out")
import tablefp  # noqa: E402


EXCL = set()


OCFIX = set(k for k in (json.load(open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "out",
                                                  "overclaim_fix.json"))) if os.path.exists(os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "out", "overclaim_fix.json")) else {}) if not k.startswith("_"))

def main() -> int:
    os.chdir(HERE)
    import classsolve as CS
    import muxanalyse as MA
    import strictgap as SG
    acc = json.load(open(os.path.join(OUT, "measured_classsolve_accepted.json")))
    # every key some machine solved (accepted or not), for the reasons of the unverified ones
    solved = set()
    for f in ("measured_classsolve.json", "classsolve_worker.json"):
        if os.path.exists(os.path.join(OUT, f)):
            solved |= set(json.load(open(os.path.join(OUT, f))))
    c = collections.Counter()
    cx = collections.Counter()                               # #54: the excluded switches, per group
    seen = set()
    global EXCL
    xp = os.path.join(OUT, "d1_excluded.json")
    EXCL = set(json.load(open(xp))["excluded"]) if os.path.exists(xp) else set()
    # Karl, 2026-12-19 (#63): D1 counts the switches the flow can currently route; switches whose source wire no switch
    # of the model drives (die edges, the grid's hole) leave the denominator until #65 unlocks or settles them
    global UNREACH
    up = os.path.join(OUT, "d1_unsupported.json")
    UNREACH = set(json.load(open(up))["switches"]) if os.path.exists(up) else set()
    # #65 (2026-12-20): the three states apart: d1_excluded (absent, #54), d1_not_drivable (not drivable on this package),
    # d1_unsupported (not yet supported); the supported denominator leaves out all three
    global NOTDRV
    nd = os.path.join(OUT, "d1_not_drivable.json")
    NOTDRV = set(json.load(open(nd))["switches"]) if os.path.exists(nd) else set()
    UNREACH = UNREACH | NOTDRV
    cu = collections.Counter()
    verified = set()                                         # every verified model switch (#71)
    cnd = {}                                                 # #65: of them, not drivable on this package                               # #63 / #65: the not-yet-supported switches (not already #54's), per group
    kinds = collections.defaultdict(collections.Counter)     # u kind -> v kind: counts per group
    why = collections.Counter()                              # unverified: why
    keys_why = collections.defaultdict(collections.Counter)   # unverified, per class key: why -> key -> switches
    unv = collections.defaultdict(list)                      # unverified switches by reason (targets for measurement)
    for (x, y) in sorted(SG.labs):
        import stwalk                                    # the shared walk (issue #23)
        for s_, d_ in stwalk.tile(x, y):
            u, v = SG.absn(s_, x, y), SG.absn(d_, x, y)
            if not (u and v):
                continue
            # each switch once (#54, 2026-12-16): 94,502 R4 -> C4 and C4 -> C4 switches are listed by both neighbouring
            # LABs' walks (711,376 listings, 616,874 switches); a switch's status doesn't depend on the listing LAB
            if (u, v) in seen:
                continue
            seen.add((u, v))
            st = SG.st.status(u, v)
            if not st.startswith("not"):
                verified.add(f"{u}->{v}")                # #71: for D1 over the hops Quartus is seen to use
            kd = f"{u.split('_X')[0]} -> {v.split('_X')[0]}"
            gone = f"{u}->{v}" in EXCL                    # #54: refused >= 2 times, never routed (out/d1_excluded.json)
            unr = not gone and f"{u}->{v}" in UNREACH     # #63: no switch of the model drives its source wire
            if unr and f"{u}->{v}" in NOTDRV:
                cnd[f"{u}->{v}"] = 1
            if st.startswith("not"):
                c["unverified"] += 1
                cx["unverified"] += gone
                cu["unverified"] += unr
                kinds[kd]["unverified"] += 1
                k = CS.key_of(u, v, SG.st.anc, MA)
                ks = "|".join(map(str, k)) if k else None
                w_ = ("no class key" if not ks else "accepted, but certify refuses it" if ks in acc
                      else "solved, not accepted" if ks in solved else "never solved (too few specimens / positions)")
                why[w_] += 1
                unv[w_].append(f"{u}->{v}")
                if ks:
                    keys_why[w_][ks] += 1                # the plan (2026-12-13): the tail per class key, not per switch
            elif st.startswith("solved for its class"):
                k = CS.key_of(u, v, SG.st.anc, MA)
                e = acc.get("|".join(map(str, k))) if k else None
                # a switch whose model code was corrected to its class code (#52, overclaim_fix.json) stays provisional
                # until it's used end to end (Kepler on #52): one data source plus a per-rule sample
                g = ("solved, two data sources agree" if e and len(e.get("sources", [])) >= 2 and f"{u}->{v}" not in OCFIX
                     else "solved, one machine (provisional)")
                c[g] += 1
                cx[g] += gone
                cu[g] += unr
                kinds[kd][g] += 1
            else:
                c["verified without solved codes"] += 1
                cx["verified without solved codes"] += gone
                cu["verified without solved codes"] += unr
                kinds[kd]["verified without solved codes"] += 1
        SG.m.clear_cache()                               # the per-tile cache grows without bound otherwise
    tot = sum(c.values())
    groups = ("verified without solved codes", "solved, two data sources agree", "solved, one machine (provisional)", "unverified")
    for g in groups:
        print(f"{g}: {c[g]} ({100 * c[g] / tot:.2f}%)")
    two = c[groups[0]] + c[groups[1]]
    print(f"total {tot}: two tests {100 * two / tot:.2f}%, provisional {100 * c[groups[2]] / tot:.2f}%, "
          f"unverified {100 * c[groups[3]] / tot:.2f}%; peak {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // 1024} MB")
    # #54 (Karl, 2026-12-16): D1 over the model minus the switches Quartus refuses and never routes
    tx = tot - sum(cx.values())
    d1x = {g: c[g] - cx[g] for g in groups}
    print(f"D1 without the {sum(cx.values())} excluded switches (#54; {dict(cx)}): total {tx}: two tests "
          f"{100 * (d1x[groups[0]] + d1x[groups[1]]) / tx:.2f}%, provisional {100 * d1x[groups[2]] / tx:.2f}%, "
          f"unverified {100 * d1x[groups[3]] / tx:.2f}%")
    # Karl, 2026-12-19 (#63): D1 = the switches the flow can currently route (#54's and the not-yet-supported ones out, #65)
    ts = tx - sum(cu.values())
    d1s = {g: d1x[g] - cu[g] for g in groups}
    print(f"D1 over the supported switches (also without the {sum(cu.values())} not yet supported ones (driven from I/O / the hole), #63 #65; {dict(cu)}): total "
          f"{ts}: verified {100 * (d1s[groups[0]] + d1s[groups[1]] + d1s[groups[2]]) / ts:.2f}%, two tests "
          f"{100 * (d1s[groups[0]] + d1s[groups[1]]) / ts:.2f}%, unverified {100 * d1s[groups[3]] / ts:.2f}%")
    print("unverified, why:", dict(why.most_common()))
    for w_, kc in sorted(keys_why.items(), key=lambda t: -sum(t[1].values())):
        ns = sorted(kc.values(), reverse=True)
        top = sum(ns[:max(1, len(ns) // 10)])
        print(f"  {w_}: {len(kc)} class keys ({sum(ns)} switches; the largest 10% of keys hold {top})")
    json.dump({w_: dict(kc) for w_, kc in keys_why.items()}, open(os.path.join(OUT, "coverage_keys.json"), "w"), indent=0)
    json.dump(dict(unv), open(os.path.join(OUT, "coverage_unverified.json"), "w"))
    big = sorted(kinds.items(), key=lambda kv: -kv[1]["unverified"])[:8]
    for kd, cc in big:
        n = sum(cc.values())
        print(f"  {kd}: {n} switches, unverified {cc['unverified']} ({100 * cc['unverified'] / n:.0f}%)")
    # Karl, 2026-12-20 (#71): D1 counts the switches Quartus is seen to use: the distinct hops between LAB routing wires
    # (R4 / C4 / R24 / C16 / LE outputs / local lines) that Quartus routed or accepted in a forced route (every committed
    # docs/goal_d/existence* file); a hop is verified when it is a verified model switch.  It grows with the corpus.
    import gzip as _gz
    import glob as _gl
    obs = set()
    for f_ in _gl.glob(os.path.join(HERE, "docs", "goal_d", "existence*.json*")):
        obs |= set(json.load(_gz.open(f_) if f_.endswith(".gz") else open(f_)).get("exists", []))
    labk = {"R4", "C4", "R24", "C16", "LE_BUFFER", "LOCAL_INTERCONNECT"}
    obs = {h for h in obs if h.split("->")[0].split("_X")[0] in labk and h.split("->")[1].split("_X")[0] in labk}
    # this script's walk doesn't list the edge entry's switches (#74, 2026-12-31: 12,000 went uncounted), nor every pin path: the
    # built strict table has them.  It must be the one built from the present tables
    p_ = os.path.join(OUT, "strict_switches_goald.json")
    if not os.path.exists(p_) or json.load(open(p_ + ".fp"))["tables"] != tablefp.fingerprint():
        raise SystemExit("out/strict_switches_goald.json isn't built from the present tables: C10LP_GOALD=1 python3 flow/sdecode.py build")
    verified |= {h for h in json.load(open(p_)) if "->" in h}
    vobs = len(verified & obs)
    print(f"D1 over the hops Quartus is seen to use (#71): {vobs} verified of {len(obs)} = {100 * vobs / max(len(obs), 1):.2f}% "
          f"(verified model switches never seen used: {len(verified - obs)})")
    json.dump({"d1 over the hops Quartus is seen to use (#71)": {"observed": len(obs), "verified": vobs,
                                                                  "verified model switches never seen": len(verified - obs)},
               "total": tot, **{g: c[g] for g in groups}, "unverified, why": dict(why),
               "d1 without excluded switches (#54)": {"total": tx, **d1x, "excluded": dict(cx)},
               "d1 over the supported switches (#54, #63)": {"total": ts, **d1s, "not yet supported": dict(cu),
                                                            "of them not drivable on this package (#65)": len(cnd)},
               "by kind": {kd: dict(cc) for kd, cc in sorted(kinds.items())}},
              open(os.path.join(OUT, "coverage.json"), "w"), indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
