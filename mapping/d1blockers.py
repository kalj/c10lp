#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# D1 tail analysis (#56): which unsolved class keys block the R4 / C4 driver muxes, and what solving them would add
import sys, json, gzip, glob, collections, os
sys.path[:0] = ["lib", "flow", "mapping"]
import basegen as B, classsolve as CS, muxanalyse as MA
acc = json.load(gzip.open(sys.argv[1]) if sys.argv[1].endswith(".gz") else open(sys.argv[1]))   # an accepted-keys table (r3-226: classsolve_accepted_sib226.json.gz)
anc = {(x, y): (f0, l0) for (x, y), f0, l0 in B.labs()}
obs = set()
for f in glob.glob("docs/goal_d/existence*.json*"):
    obs |= set(json.load(gzip.open(f) if f.endswith(".gz") else open(f)).get("exists", []))
ins = collections.defaultdict(set)
for h in obs:
    u, v = h.split("->")
    if v.startswith(("R4_", "C4_")):
        ins[v].add(u)
strict = set(json.load(open("out/strict_switches_goald.json")))
held = json.load(open("out/assoc_hold.json")); hk = set(held.get("held_class_keys", {}))
mux_blk, mux_gain, why_key = {}, {}, {}
for v, us in ins.items():
    blk = set()
    for u in us:
        k = CS.key_of(u, v, anc, MA); ks = "|".join(map(str, k)) if k else f"nokey:{u.split('_X')[0]}->{v.split('_X')[0]}"
        e = acc.get(ks) if k else None
        if not e:
            blk.add(ks); why_key[ks] = "no key" if not k else "not solved"
        elif ks in hk or e.get("contradicted"):
            blk.add(ks); why_key[ks] = "held / contradicted"
    gain = sum(1 for u in us if f"{u}->{v}" not in strict)
    if blk and gain:
        mux_blk[v], mux_gain[v] = frozenset(blk), gain
print(f"R4/C4 muxes with observed inputs {len(ins)}; blocked with uncertified inputs {len(mux_blk)}, holding {sum(mux_gain.values())} uncertified seen-used PIPs")
print("blockers per mux:", sorted(collections.Counter(min(len(b), 6) for b in mux_blk.values()).items()))
keyw = collections.Counter()
for v, b in mux_blk.items():
    for k in b: keyw[k] += mux_gain[v] / len(b)
print("distinct blocking keys", len(keyw), "| by reason", collections.Counter(why_key[k] for k in keyw))
order = [k for k, _ in keyw.most_common()]
for n in (100, 500, 1000, 2000, 5000, 10000, len(order)):
    top = set(order[:n]); pips = sum(g for v, g in mux_gain.items() if mux_blk[v] <= top)
    print(f"solve the top {n:6} keys -> {sum(1 for v in mux_blk if mux_blk[v] <= top):6} muxes unblocked, {pips:7} PIPs (D1 +{100*pips/1151079:.2f} pts, upper bound)")
print("top blocking keys:", [(k, round(w)) for k, w in keyw.most_common(8)])
kk = collections.Counter(k.split("|")[0] + "->" + (k.split("|")[4] if k.count("|") >= 4 else "?") for k in order[:1000])
print("kinds among the top 1000:", kk.most_common(6))
