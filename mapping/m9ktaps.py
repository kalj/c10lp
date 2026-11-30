#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""M8: the M9K's local interconnect taps, structurally: three tap banks of three frames (lines 0-14: +278..280, 15-31:
-12..-10, 32-37: -9..-7, 38-47: +270..272 from the M9K column's first frame), a row pair per line (found by lift:
cells set when the line is used, almost never otherwise), and per (line, source) the 2-cell code read off each
build's residual (diff minus ROM-mode and address-mux cells).  Learned on all but the first corpus batch; that batch
is the held-out check.

  m9ktaps.py        -> out/m9k_taps.json
"""
import json, collections, re, sys, os
HERE0 = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(HERE0)
sys.path[:0] = ['lib', 'flow', 'mapping']
os.environ.setdefault('FR0', '-40')
__file__ = os.path.abspath('mapping/m9kexplain.py')
exec(open('mapping/m9kexplain.py').read().split("train = [d for d")[0].split('"""', 2)[2])   # loads data (name, diff, hops, addr)
am = MA.fit(MA.corpus())
def addr_cells(addr):
    out = set()
    for p, l in addr:
        c = MA.cells(am, p, l)
        if c: out |= {(f, r, 1) for f, r in c}
    return out
common = set.intersection(*(d[1] for d in data))
rows = {}
used = collections.defaultdict(list); notused = collections.Counter(); nb = len(data)
resid = {}
for name, df, hs, addr in data:
    r = df - common - addr_cells(addr); resid[name] = r
    lines = {h[5]: h for h in hs if h[4] == 'LOCAL_INTERCONNECT' and h[6] == 0 and h[7] == 0}
    for l, h in lines.items(): used[l].append((name, h))
region = {}
for l, lst in used.items():
    cu = collections.Counter(c for n, _h in lst for c in resid[n])
    names = {n for n, _h in lst}
    cn = collections.Counter(c for n, *_ in data if n not in names for c in resid[n])
    nu, nn = len(lst), nb - len(lst)
    region[l] = sorted(c for c, k in cu.items() if k / nu > 0.25 and cn[c] / max(nn, 1) < 0.02)
def bank(l):
    return (278, 279, 280) if l <= 14 else (-12, -11, -10) if l <= 31 else (-9, -8, -7) if l <= 37 else (270, 271, 272)
lrows = {}
for l, reg in region.items():
    c = collections.Counter(r for f, r, v in reg if f in bank(l))
    if len(c) >= 1:
        top = [r for r, _n in c.most_common(2)]
        if len(top) == 1: top = [top[0], top[0] - 1 if top[0] % 4 in (1, 3) else top[0] + 1]
        lrows[l] = sorted(top, reverse=True)
held = set(json.load(open('out/m9kcorpus_1_jobs.json')))
def code(name, l):
    ra, rb = lrows[l]; return frozenset((f, r) for f, r, v in resid[name] if f in bank(l) and r in (ra, rb))
# keys per M9K column (13 / 25): their neighbourhoods differ (X12's spine frames, X24 a LAB), and keys pooled over
# both were refused by Quartus at X13 (rom2)
# and per row phase (y mod 4): wire indices rotate with the row; a key seen only at y = 2 was refused at y = 11
colof = lambda name: (lambda m: f"{m[1]}|{int(m[2]) % 4}")(re.search(r"-X(\d+)_Y(\d+)", name))
codes = collections.defaultdict(collections.Counter)
for l, lst in used.items():
    if l not in lrows: continue
    for name, h in lst:
        if name in held: continue
        codes[(l, (colof(name),) + h[:4])][code(name, l)] += 1
model = {k: c.most_common(1)[0][0] for k, c in codes.items() if c.most_common(1)[0][1] >= 2 and c.most_common(1)[0][1] >= 0.8 * sum(c.values())}
incons = sum(1 for k, c in codes.items() if c.most_common(1)[0][1] < 0.8 * sum(c.values()))
ok = bad = unk = 0
for l, lst in used.items():
    if l not in lrows: continue
    for name, h in lst:
        if name not in held: continue
        k = (l, (colof(name),) + h[:4])
        if k not in model: unk += 1
        elif model[k] == code(name, l): ok += 1
        else: bad += 1
print('lines with rows', len(lrows), 'keys', len(codes), 'model', len(model), 'inconsistent', incons)
print(f'held-out taps: right {ok}, wrong {bad}, unknown {unk}')
# the table itself from every build
codes = collections.defaultdict(collections.Counter)
for l, lst in used.items():
    if l not in lrows: continue
    for name, h in lst:
        codes[(l, (colof(name),) + h[:4])][code(name, l)] += 1
model = {k: c.most_common(1)[0][0] for k, c in codes.items() if c.most_common(1)[0][1] >= 2 and c.most_common(1)[0][1] >= 0.8 * sum(c.values())}
json.dump({"about": "M8: M9K local interconnect taps (m9ktaps.py): per line its tap bank frames and row pair; per "
                   "(line, source) the cells (frame, row) relative to the M9K column's first frame and the row anchor; "
                   "source = (type, index, dx, dy) from the M9K site; key column|y mod 4|line|type|index|dx|dy",
           "rows": {str(l): r for l, r in lrows.items()},
           "taps": {f"{s[0]}|{l}|{s[1]}|{s[2]}|{s[3]}|{s[4]}": sorted(c) for (l, s), c in model.items()}},
          open("out/m9k_taps.json", "w"), indent=0)
