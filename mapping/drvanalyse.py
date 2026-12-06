#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""R3: R4 / C4 driver codes from the source-LAB areas muxenum.py records (src_cells).  Only source LABs that host one
entry and whose driver area (rows -153..+3, both LABs below) holds no target LAB; LE frames (-12..+12) excluded;
background from same-source samples whose model driver rows are 5+ away.  Compared with the switch model."""
import json, collections, sys, glob
sys.path[:0] = ['lib', 'flow', 'mapping', 'hwtests']
import switchmodel as S, basegen as B, lutpos
m = S.Model()
anc = {(x, y): (f0, l0) for (x, y), f0, l0 in B.labs()}
def le_zone(t, n):
    c = lutpos._predict_phys(t[0], t[1], n); rows = {ci[1] + lutpos.PLANE_START[ci[2]] - anc[t][1] for ci in c}
    return min(rows) - (2 if (n // 2) % 2 else 0), max(rows)
r = {}
for f in ['out/muxenum.json'] + glob.glob('out/muxenum_*.json'): r.update(json.load(open(f)))
import os as _os
import muxanalyse as MA
# anchors: driver codes already accepted (the previous table; run again until it stops growing)
prev = json.load(open('out/measured_drv_class.json')) if _os.path.exists('out/measured_drv_class.json') else {}
# anchors also from drivers accepted at their own position (out/measured_drv_here.json, 2026-12-06)
prev_here = json.load(open('out/measured_drv_here.json')) if _os.path.exists('out/measured_drv_here.json') else {}
def anchor(h2, sx, sy):
    k_ = dkey(h2, sx, sy)
    if k_ in prev: return frozenset(map(tuple, prev[k_]['code']))
    if f'{h2[0]}->{h2[1]}' in prev_here: return frozenset(map(tuple, prev_here[f'{h2[0]}->{h2[1]}']['code']))
    return None
def dkey(h, sx, sy):
    return (f"{int(h[0].rsplit('_I', 1)[1])}|{h[1].split('_X')[0]}|{int(h[1].rsplit('_I', 1)[1])}|"
            f"{int(h[1].split('_X')[1].split('_')[0]) - sx}|{int(h[1].split('_Y')[1].split('_')[0]) - sy}|{MA.pclass(sx, sy)}")
res = collections.Counter(); ex = []; codes = collections.defaultdict(list); bycls = collections.defaultdict(list)
here = collections.defaultdict(list)   # hop -> codes measured at its own position
for e in r.values():
    nsrc = collections.Counter((en[0], en[1]) for en in e.get('entries', []))
    for en in e.get('entries', []):
        sx, sy, n = en[0], en[1], en[2]
        if nsrc[(sx, sy)] > 1:
            res['source LAB shared with another entry'] += 1; continue   # its probes land in the same area
        tg = {(e2[3], e2[4]) for e2 in e.get('entries', [])}
        if any(abs(tx - sx) <= 1 and -3 <= ty - sy <= 1 for tx, ty in tg):
            res['a target LAB inside the driver area'] += 1; continue    # (rows -153..3: the 2 LABs below too)
        lo, hi = le_zone((sx, sy), n)
        smp = []
        for k, v in e.get('probes', {}).items():
            if v.get('honoured') and v.get('src_cells') is not None and v.get('path') and len(v['path']) >= 3 and v['path'][0].startswith(f"LE_BUFFER_X{sx}_Y{sy}_"):
                s = frozenset(tuple(c) for c in v['src_cells'] if not -12 <= c[0] <= 12)
                smp.append(((v['path'][0], v['path'][1]), s))
        # the base's own route: the same design (background) with its own first hop, recorded too
        bs = e.get('base', {}).get(f"{sx},{sy}")
        if bs and bs.get('src_cells') is not None and len(bs.get('path', [])) == 3 and bs['path'][0].startswith(f"LE_BUFFER_X{sx}_Y{sy}_"):
            hb = (bs['path'][0], bs['path'][1])
            if all(h_ != hb for h_, _ in smp):
                smp.append((hb, frozenset(tuple(c) for c in bs['src_cells'] if not -12 <= c[0] <= 12)))
        if len({h for h, _ in smp}) < 2: res['fewer than 2 first hops'] += len(smp); continue
        f0, l0 = anc[(sx, sy)]
        def rows(h):
            b_ = m.bits(*h)
            return {i + lutpos.PLANE_START[p] - l0 for f, i, p in b_} if b_ else set()
        for h, s in smp:
            rh = rows(h)
            # a reference first hop 3+ model rows away (was 5: checked 2026-12-03, every earlier entry reproduced
            # and none of 1,154 new entries misses a model cell; at 0 rows a code came out empty)
            others = [s2 for h2, s2 in smp if h2[1] != h[1] and rh and rows(h2)
                      and min(abs(a - b_) for a in rh for b_ in rows(h2)) >= 3]
            if others:
                code = s - frozenset.intersection(s, *others)
            else:
                # a slot's drivers sit within a few rows (and a driver mux belongs to the wire, so other slots'
                # drivers onto it share cells): then an anchor, another first hop of this entry (same base, same
                # background) whose code is accepted: its background is its sample minus that code, exactly
                bgs = [s2 - anchor(h2, sx, sy) for h2, s2 in smp
                       if h2 != h and anchor(h2, sx, sy) is not None and anchor(h2, sx, sy) <= s2]
                if not bgs:
                    res['no distant reference'] += 1; continue
                res['anchor reference'] += 1
                code = s - frozenset.intersection(*bgs)
            b = m.bits(*h)
            pred = frozenset((f - f0, i + lutpos.PLANE_START[p] - l0) for f, i, p in b) if b else None
            k = 'no model code' if pred is None else 'exactly the model' if pred == code else 'model within measured' if pred <= code else 'differs'
            res[k] += 1
            codes[(h[0].split('_X')[0], h[1].split('_X')[0], int(h[0].rsplit('_I',1)[1]), int(h[1].rsplit('_I',1)[1]), int(h[1].split('_X')[1].split('_')[0]) - sx, int(h[1].split('_Y')[1].split('_')[0]) - sy, sx % 8, (sx + sy) % 4)].append(code)
            dk = dkey(h, sx, sy)
            bycls[dk].append((tuple(sorted(code)), (sx, sy)))
            here[f"{h[0]}->{h[1]}"].append(tuple(sorted(code)))
            if k in ('differs', 'model within measured') and len(ex) < 6: ex.append((h, m.why.get(h), sorted(code - pred), 'missing', sorted(pred - code)))
print(dict(res))
many = [v for v in codes.values() if len(v) > 1]
print('driver codes measured more than once (same key and class):', len(many), 'identical:', sum(all(x == v[0] for x in v) for v in many))
for x in ex: print(' ', x)

# peeled driver codes (mapping/peel.py --drivers: read from Quartus's corpus builds) are measurements too
if _os.path.exists('out/peeled_drv.json'):
    for h, ms_ in json.load(open('out/peeled_drv.json')).items():
        u_, v_ = h.split('->')
        sx_, sy_ = int(u_.split('_X')[1].split('_')[0]), int(u_.split('_Y')[1].split('_')[0])
        dk_ = (f"{int(u_.rsplit('_I', 1)[1])}|{v_.split('_X')[0]}|{int(v_.rsplit('_I', 1)[1])}|"
               f"{int(v_.split('_X')[1].split('_')[0]) - sx_}|{int(v_.split('_Y')[1].split('_')[0]) - sy_}|{MA.pclass(sx_, sy_)}")
        for code_, _b in ms_:
            bycls[dk_].append((tuple(sorted(map(tuple, code_))), (sx_, sy_)))
# the driver class table (goal C): a code identical at >= 3 source positions of the class, every other measurement of
# the key a superset (a stray pair)
acc, rej = {}, collections.Counter()
for k, ms in bycls.items():
    ok = None
    for c, _n in collections.Counter(c for c, _p in ms).most_common():
        pos = {p_ for c2, p_ in ms if c2 == c}
        if len(pos) >= 3 and all(set(c) <= set(c2) for c2, _p in ms):
            ok = (c, sorted(pos))
            break
    if ok:
        acc[k] = {"code": [list(x) for x in ok[0]], "positions": ok[1]}
    else:
        rej["fewer than 3 positions" if len({p_ for _c, p_ in ms}) < 3 else "disagreement"] += 1
json.dump(acc, open('out/measured_drv_class.json', 'w'), separators=(',', ':'))
print(f"driver class table: {len(acc)} codes accepted, not yet: {dict(rej)} -> out/measured_drv_class.json")

# drivers measured at their own position (goal C, 2026-12-06): accepted for that position when >= 2 separable
# measurements (different bases) are identical and none differs, as line selects "accepted at their position"
hacc = {h: {"code": [list(x) for x in ms[0]], "n": len(ms)} for h, ms in here.items() if len(ms) >= 2 and len(set(ms)) == 1}
json.dump(hacc, open('out/measured_drv_here.json', 'w'), separators=(',', ':'))
print(f"drivers accepted at their position: {len(hacc)} (of {len(here)} measured there; "
      f"{sum(1 for ms in here.values() if len(set(ms)) > 1)} with differing measurements)")
