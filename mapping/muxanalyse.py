#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""R2 analysis of out/muxenum.json: per base and target, the background is the cells common to the base build and
every honoured probe of that target in it (other nets are fixed by the .rcf, and selections of different lines
share nothing); the rest is the select code plus the target LE's input-mux cells for that line and slot.  Compared
with the switch model's codes; the input-mux remainder must agree across wires and targets."""
import json, collections, sys
sys.path[:0] = ['lib', 'flow', 'mapping', 'hwtests']
import switchmodel as S, basegen as B, lutpos
m = S.Model()
anc = {(x, y): (f0, l0) for (x, y), f0, l0 in B.labs()}
r = json.load(open('out/muxenum.json'))
rows = []
for job, e in r.items():
    ds = e.get('dslot', 0)
    per_t = collections.defaultdict(list)
    for k, v in e.get('probes', {}).items():
        if v['honoured'] and v['cells'] is not None:
            w, L = k.split('->'); t = (int(L.split('_X')[1].split('_')[0]), int(L.split('_Y')[1].split('_')[0]))
            per_t[t].append((w, int(L.rsplit('_I', 1)[1]), frozenset(map(tuple, v['cells']))))
    for t, ps in per_t.items():
        base = e['base'].get(f"{t[0]},{t[1]}")
        if not base or len({p[1] for p in ps}) < 2: continue
        bg = frozenset.intersection(frozenset(map(tuple, base['cells'])), *[p[2] for p in ps])
        for w, L, cells in ps:
            rows.append((t, ds, w, L, cells - bg))
lutin = collections.defaultdict(list)
res = collections.Counter(); ex = []
for t, ds, w, L, rest in rows:
    Ln = f"LOCAL_INTERCONNECT_X{t[0]}_Y{t[1]}_N0_I{L}"; b = m.bits(w, Ln); f0, l0 = anc[t]
    pred = frozenset((f - f0, i + lutpos.PLANE_START[p] - l0) for f, i, p in b) if b else None
    if pred is None: res['model has no code'] += 1; continue
    if pred <= rest:
        res['model code within measured'] += 1; lutin[(t, ds, L)].append(rest - pred)
    else:
        res['model cell missing in measured'] += 1
        if len(ex) < 6: ex.append((w, L, m.why.get((w, Ln)), sorted(rest), sorted(pred)))
print(len(rows), dict(res))
same = sum(len(set(v)) == 1 for v in lutin.values() if len(v) > 1); multi = sum(1 for v in lutin.values() if len(v) > 1)
print('remainder (input mux) identical across wires for the same (target, slot, line):', same, 'of', multi)
for k, v in list(lutin.items())[:4]: print(' ', k, [sorted(x) for x in v][:3])
for x in ex: print('  MISSING', x)
