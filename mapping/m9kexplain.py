#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""M8: how much of each M9K corpus build the tables explain, in the M9K's frames (-2..15 and 268..280 from the
column's first frame, the site's rows): ROM-mode cells, the address muxes (m9kaddr.py) and hop cells learned with
explain-away (keys in order of support take the intersection of their builds' residuals; MINU uses at 2+ sites).

  m9kexplain.py [HELD_OUT_JOBS.json]      (MINU=N, default 3)
Findings so far: the M9K's local interconnect taps sit in frames 278-280 with a row pair per line (line 1: -3/-4,
line 2: -7/-8, ...) and two cells per (line, source), the code depending on the source's index too (a table, like
the LAB taps).
"""
# per build: the M9K-frame diff (frames -2..15 and 268..280 relative to the column, rows -69..0 of the site) vs the
# cells the tables predict (ROM mode, address muxes, hops); held-out: tables learned without the builds of jobs list
import json, glob, collections, re, sys, os
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(HERE)
sys.path[:0] = [os.path.join(HERE, d) for d in ('lib', 'flow', 'mapping')]
import basegen as B, routemap as R, xdev, lutpos, routegraph as G, m9kaddr as MA
held = set(json.load(open(sys.argv[1]))) if len(sys.argv) > 1 else set()
L = list(B.labs()); anc = {y: l0 for (_x, y), _f, l0 in L}; col = {x: R._col_frame(x) for x in range(42)}
F0 = {13: col[14] - 300, 25: col[26] - 300}
base = open('out/lo_quartus_0000.rbf', 'rb').read()
bit = lambda b, c: b[32 + c[0] * 255 + c[1]] >> c[2] & 1
N = re.compile(r'(\w+?)_X(\d+)_Y(\d+)_N0_I(\d+)$')
FR = [*range(int(os.environ.get('FR0', '-2')), 16), *range(268, 281)]
def diff(name, sx, sy):
    buf = xdev.load('out', name); out = set()
    for fr in FR:
        for r in range(-69, 1):
            c = G.cell_of(F0[sx] + fr, anc[sy] + r)
            if c and bit(buf, c) != bit(base, c): out.add((fr, r, bit(buf, c)))
    return out
def hops(f, sx, sy):
    hs, addr = [], []
    for bl in json.load(open(f))['nets'].values():
        for b in bl:
            p = b['path']
            m = re.match(r'PORTAADDR\[(\d+)\]', b['dest'][1])
            if p and m: addr.append((int(m[1]), int(p[-1].split('_I')[-1])))
            for u, v in zip(p, p[1:]):
                mu, mv = N.match(u), N.match(v)
                if not mu or not mv: continue
                hs.append((mu[1], int(mu[4]), int(mu[2]) - sx, int(mu[3]) - sy, mv[1], int(mv[4]), int(mv[2]) - sx, int(mv[3]) - sy))
    return hs, addr
files = sorted(xdev.bglob('out', 'c10_016__romx-*.rcfroutes.json'))
data = []
for f in files:
    name = os.path.basename(f)[:-len('.rcfroutes.json')]
    if xdev.load('out', name) is None: continue
    sx, sy = map(int, re.search(r'romx-X(\d+)_Y(\d+)', name).groups())
    hs, addr = hops(f, sx, sy)
    data.append((name, diff(name, sx, sy), hs, addr))
train = [d for d in data if d[0] not in held] ; test = [d for d in data if d[0] in held] or data
common = set.intersection(*(d[1] for d in train))
uses = collections.defaultdict(list)
for name, df, hs, addr in train:
    for h in set(hs): uses[h].append(df)
MINU = int(os.environ.get('MINU', '3'))
am = MA.fit(MA.corpus())
def addr_cells(addr):
    out = set()
    for p, l in addr:
        c = MA.cells(am, p, l)
        if c: out |= {(f, r, 1) for f, r in c}
    return out
# explain away: residual per build = diff - common - address cells; keys in order of support, each takes the
# intersection of its builds' residuals and removes those cells from them
res = {name: df - common - addr_cells(addr) for name, df, hs, addr in train}
byh = collections.defaultdict(list)
for name, df, hs, addr in train:
    for h in set(hs): byh[h].append(name)
hm = {}
for _ in range(2):
    for h in sorted(byh, key=lambda h: -len(byh[h])):
        if len(byh[h]) < MINU or len({n.split('-A')[0] for n in byh[h]}) < 2: continue
        c = set.intersection(*(res[n] | hm.get(h, set()) for n in byh[h]))
        hm[h] = c
    # recompute residuals with all claims removed except each key's own
    claimed = collections.defaultdict(set)
    for h, c in hm.items():
        for n in byh[h]: claimed[n] |= c
    res = {name: df - common - addr_cells(addr) - claimed[name] for name, df, hs, addr in train}
tot = collections.Counter()
for name, df, hs, addr in test:
    pred = set(common)
    for h in hs: pred |= hm.get(h, set())
    for p, l in addr:
        c = MA.cells(am, p, l)
        if c: pred |= {(f, r, 1) for f, r in c}
    tot['actual'] += len(df); tot['right'] += len(df & pred); tot['extra'] += len(pred - df); tot['missed'] += len(df - pred)
    tot['exact builds'] += df == pred
    tot['unknown hops'] += sum(1 for h in set(hs) if h not in hm and (h[4] in ('LOCAL_INTERCONNECT', 'M4K_LEFT_CONTROL_INPUT') and h[6] == 0 and h[7] == 0 or h[0] == 'M4K_BUFFER'))
print(len(train), 'train,', len(test), 'test builds:', dict(tot))
mc = collections.Counter(); ec = collections.Counter()
for name, df, hs, addr in test:
    pred = set(common) | addr_cells(addr)
    for h in hs: pred |= hm.get(h, set())
    mc.update(df - pred); ec.update(pred - df)
print('most missed:', mc.most_common(12)); print('most extra:', ec.most_common(8))
print('---- taps by line')
byline = collections.defaultdict(list)
for h, c in hm.items():
    if h[4] == 'LOCAL_INTERCONNECT' and h[6] == 0 and h[7] == 0 and h[0] in ('R4', 'C4', 'LE_BUFFER') and c:
        byline[h[5]].append((h[0], h[1], h[2], h[3], sorted((f, r) for f, r, _v in c)))
for ln in sorted(byline)[:14]:
    print('line', ln, [(f'{t}{i}@{dx},{dy}', c) for t, i, dx, dy, c in byline[ln]][:5])
print('---- tap encodings')
rowc = collections.defaultdict(collections.Counter)
for ln, lst in byline.items():
    for t, i, dx, dy, c in lst:
        for f, r in c:
            if 278 <= f <= 280: rowc[ln][r] += 1
rows = {ln: sorted((r for r, _n in c.most_common(2)), reverse=True) for ln, c in rowc.items() if len(c) >= 2}
print('line rows:', {ln: r for ln, r in sorted(rows.items())})
enc = collections.defaultdict(collections.Counter)
for ln, lst in byline.items():
    if ln not in rows: continue
    ra, rb = rows[ln]
    for t, i, dx, dy, c in lst:
        cc = [(f, 'a' if r == ra else 'b' if r == rb else '?') for f, r in c if 278 <= f <= 280]
        if len(cc) == len(c) and '?' not in str(cc) and len(cc) == 2:
            enc[(t, dx, dy)][tuple(sorted(cc))] += 1
for k in sorted(enc, key=lambda k: -sum(enc[k].values()))[:16]: print(k, dict(enc[k]))
