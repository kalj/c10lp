#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#84: does a class border read from the wires' shapes hold?  Inputs are committed records only:
out/goald_exists.json (the switches that exist), out/measured_classsolve_accepted.json (the accepted class codes),
out/position_confirmed.json, and optionally the r3-288 probe records (a directory with r3288_chunk0N.json.gz).

  python3 checks/shape84/test_shape.py [DIR_WITH_R3288_CHUNKS]

The key of a switch: its turn (kinds, indices, offset), both wires' shapes (shape.Geo.wire), x mod 8 and y mod 4.
Test 1: do switches with one key have one accepted code?   Test 2: leave one class out.   Test 3: the known flaws."""
import collections, glob, gzip, json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
import shape as S  # noqa: E402

P = S.load(os.path.join(ROOT, "out", "goald_exists.json")); G = S.Geo(P)
acc = json.load(open(os.path.join(ROOT, "out", "measured_classsolve_accepted.json")))
code = {k: frozenset(map(tuple, v["code"])) for k, v in acc.items() if isinstance(v, dict) and "code" in v}
W = {}
def wire(w):
    if w not in W: W[w] = G.wire(w)
    return W[w]
def turn(p): return (p[0], p[1], p[2] - p[6], p[3] - p[7], p[4], p[5])
kof = {p: (turn(p), wire(p[:4]), wire(p[4:]), p[6] % 8, p[7] % 4) for p in P}
g = collections.defaultdict(lambda: collections.defaultdict(set))          # key -> code -> classes
for p, k in P.items():
    if k in code: g[kof[p]][code[k]].add(k)
print(f"switches {len(P)}, with an accepted class code {sum(k in code for k in P.values())}; keys {len(set(kof.values()))}, with a code {len(g)}")
mixed = {kk: v for kk, v in g.items() if len(v) > 1}
print(f"test 1: keys whose classes have different codes: {len(mixed)}")
for kk, v in mixed.items():
    print("   ", kk[0], kk[1:3], [(sorted(c), sorted(x.split('|')[-1] for x in cls)[:4]) for c, cls in v.items()])
r = w = none = 0
for p, k in P.items():
    if k not in code: continue
    others = {c for c, cls in g[kof[p]].items() if len(cls) > 1 or k not in cls}
    if not others: none += 1
    elif others == {code[k]}: r += 1
    else: w += 1
print(f"test 2: leave one class out: right {r}, wrong {w}, no other class with the key {none}")
nocode = [p for p, k in P.items() if k not in code]
print(f"switches without a class code {len(nocode)}: sharing a key with a coded class {sum(len(g.get(kof[p], ())) == 1 for p in nocode)},"
      f" with two or more coded classes {sum(len(g.get(kof[p], ())) == 1 and len(next(iter(g[kof[p]].values()))) >= 2 for p in nocode)}")
right, wrong = {}, {}
for f in sorted(glob.glob(os.path.join(sys.argv[1], "r3288_chunk0*.json.gz"))) if len(sys.argv) > 1 else ():
    for h, v in json.load(gzip.open(f)).items():
        o = [set(map(tuple, x)) for x in v.get("observations", [])] if isinstance(v, dict) else []
        if len(o) >= 4:
            c = frozenset(map(tuple, v["code"])); (right if all(c <= x for x in o) else wrong)[S.pip(h)] = c
conf = {S.pip(h) for h in json.load(open(os.path.join(ROOT, "out", "position_confirmed.json")))["confirmed"]} | set(right)
print(f"test 3: r3-288 right {len(right)}, wrong {len(wrong)}; wrong ones sharing a key with a right one: {sum(any(kof[q] == kof[p] for q in right) for p in wrong)}")
for h in ("C4_X37_Y17_N0_I5->R4_X38_Y17_N0_I16", "LE_BUFFER_X5_Y10_N0_I22->LOCAL_INTERCONNECT_X4_Y10_N0_I11", "LE_BUFFER_X15_Y28_N0_I0->R4_X16_Y28_N0_I2"):
    p = S.pip(h); same = [q for q in P if P[q] == P[p] and q != p]; k = [q for q in same if kof[q] == kof[p]]
    print(f"   {h}: class of {len(same) + 1} positions, {len(k)} others share its key {sorted({(q[6], q[7]) for q in k})[:6]}, confirmed among them {sum(q in conf for q in k)}")
