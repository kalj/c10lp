#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""M8: hop cells around the M9K from the m9kcorpus.py builds (intersection learner; a first table, unvalidated).
Also compares the M9K taps with the LAB tap model (rows agree for 17 of 56 keys: no simple frame map).

  m9khops.py        -> out/m9k_hops.json
"""
import json, glob, collections, re, sys, os
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(HERE)
sys.path[:0] = [os.path.join(HERE, d) for d in ('lib', 'flow', 'mapping')]
import basegen as B, routemap as R, xdev, lutpos, m9kaddr as MA
import numpy as np
L = list(B.labs()); anc = {y: l0 for (_x, y), _f, l0 in L}; col = {x: R._col_frame(x) for x in range(42)}
base = open('out/lo_quartus_0000.rbf', 'rb').read()
F0 = {13: col[14] - 300, 25: col[26] - 300}
bz = np.unpackbits(np.frombuffer(base[32:], dtype=np.uint8), bitorder='little')
N = re.compile(r'(\w+?)_X(\d+)_Y(\d+)_N0_I(\d+)$')
uses = collections.defaultdict(list); allrel = []
for f in sorted(xdev.bglob('out', 'c10_016__romx-*.rcfroutes.json')):
    name = f.split('/')[-1][:-len('.rcfroutes.json')]
    buf = xdev.load('out', name)
    if buf is None: continue
    sx, sy = map(int, re.search(r'romx-X(\d+)_Y(\d+)', name).groups())
    bb = np.unpackbits(np.frombuffer(buf[32:], dtype=np.uint8), bitorder='little')
    rel = set()
    for i in np.nonzero(bb != bz)[0]:
        byte, b = divmod(int(i), 8); fr, by = divmod(byte, 255)
        if fr < 37 or by >= 253: continue
        rel.add((fr - F0[sx], by + lutpos.PLANE_START[b] - anc[sy], int(bb[i])))
    allrel.append(rel)
    for bl in json.load(open(f))['nets'].values():
        for b in bl:
            p = b['path']
            for u, v in zip(p, p[1:]):
                mu, mv = N.match(u), N.match(v)
                if not mu or not mv: continue
                if not (int(mv[2]) == sx and int(mv[3]) == sy and mv[1] in ('LOCAL_INTERCONNECT', 'M4K_LEFT_CONTROL_INPUT')) and mu[1] != 'M4K_BUFFER':
                    continue
                if mu[1] == 'M4K_BUFFER' and not (int(mu[2]) == sx and int(mu[3]) == sy): continue
                key = (mu[1], int(mu[4]), int(mu[2]) - sx, int(mu[3]) - sy, mv[1], int(mv[4]), int(mv[2]) - sx, int(mv[3]) - sy)
                uses[key].append(rel)
COMMON = set.intersection(*allrel)
res = collections.Counter(); model = {}
for k, lst in uses.items():
    if len(lst) < 3: res['<3 uses'] += 1; continue
    c = set.intersection(*lst) - COMMON
    model[k] = sorted(c); res[f'{min(len(c), 5)} cells'] += 1
print(len(uses), 'hop keys', dict(res))
kinds = collections.defaultdict(collections.Counter)
for k, v in model.items(): kinds[(k[0], k[4])][len(v)] += 1
for kk, c in kinds.items(): print(kk, sorted(c.items()))
for k, v in list(model.items())[:12]: print(k, len(uses[k]), v[:6])
print('---- LAB analog comparison')
import switchmodel as S
sm = S.Model()
LABS = {xy: (f0, l0) for xy, f0, l0 in L}
fmap = collections.Counter(); agree = collections.Counter()
for k, v in model.items():
    if k[4] != 'LOCAL_INTERCONNECT' or k[0] not in ('R4', 'C4') or not v or len(v) > 3: continue
    ut, ui, udx, udy, vt, vi, vdx, vdy = k
    for X, Y in ((13, 10), (13, 5), (13, 20), (25, 10), (25, 20)):
        lx = X + 1
        if (lx, Y) not in LABS: continue
        u = f'{ut}_X{X + udx + 1}_Y{Y + udy}_N0_I{ui}'; w = f'LOCAL_INTERCONNECT_X{lx}_Y{Y}_N0_I{vi}'
        try: b = sm.bits(u, w)
        except Exception: b = None
        if not b: continue
        f0, l0 = LABS[(lx, Y)]
        lab = sorted((c[0] - f0, c[1] + lutpos.PLANE_START[c[2]] - l0) for c in b)
        m9 = sorted((c[0] - 300, c[1]) for c in v if c[2] == 1)
        agree[[r for _f, r in lab] == [r for _f, r in m9]] += 1
        if [r for _f, r in lab] == [r for _f, r in m9]:
            for (fl, _), (fm, _) in zip(lab, m9): fmap[(fl, fm)] += 1
        break
print('rows agree:', dict(agree)); print('frame map (LAB f -> M9K f, rel. to the east LAB column f0):', sorted(fmap.items()))
out = {"about": "M8: cells of hops into / out of the M9K (m9kcorpus.py builds; intersection of each hop's builds' "
                 "diffs minus the ROM-mode cells, relative to the M9K column's first frame and the row anchor); "
                 "key ut|ui|udx|udy|vt|vi|vdx|vdy (u, v relative to the M9K site); value [cells [f, r, val], uses]",
       "hops": {"|".join(map(str, k)): [v, len(uses[k])] for k, v in model.items()}}
json.dump(out, open('out/m9k_hops.json', 'w'), indent=0)
print('m9k_hops.json', len(out['hops']))
