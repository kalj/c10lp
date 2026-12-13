#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""M10: the embedded multiplier's input port mux (DATAA[k] / DATAB[k] from the multiplier column's own local lines), from
the mulx: corpus (m9kcorpus.py mulx): the same structure as the M9K address mux (m9kaddr.py fit: a row pair per port,
two cells per line, group frames -8..-2 and the enable frame -1 from the column start, f0(next LAB column) - 28).
Ports 2, 5, ... of each operand: a second bank (enable frame 0).

  dspport.py        -> out/dsp_port.json (ports: A0..17 = 0..17, B0..17 = 100..117)
"""
import os
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import json, glob, collections, re, sys, os
sys.path[:0] = ['lib', 'flow', 'mapping']
import basegen as B, routemap as R, xdev, lutpos
import numpy as np
anc = {y: l0 for (_x, y), _f, l0 in B.labs()}; col = {x: R._col_frame(x) for x in range(42)}
base = open('out/lo_quartus_0000.rbf', 'rb').read()
F0 = {18: col[19] - 28, 34: col[35] - 28}
bz = np.unpackbits(np.frombuffer(base[32:], dtype=np.uint8), bitorder='little')
uses = collections.defaultdict(list); allrel = []
for f in sorted(xdev.bglob('out', 'c10_016__mulx-*.rcfroutes.json')):
    name = os.path.basename(f)[:-len('.rcfroutes.json')]
    buf = xdev.load('out', name)
    if buf is None: continue
    sx, sy = map(int, re.search(r'-X(\d+)_Y(\d+)-', name).groups())
    bb = np.unpackbits(np.frombuffer(buf[32:], dtype=np.uint8), bitorder='little')
    rel = set()
    for i in np.nonzero(bb != bz)[0]:
        byte, bt = divmod(int(i), 8); fr, by = divmod(byte, 255)
        if fr < 37 or by >= 253: continue
        r_ = (fr - F0[sx], by + lutpos.PLANE_START[bt] - anc[sy], int(bb[i]))
        if -30 <= r_[0] <= 30 and -80 <= r_[1] <= 10: rel.add(r_)
    allrel.append(rel)
    for bl in json.load(open(f))['nets'].values():
        for b in bl:
            m = re.match(r'DATA([AB])\[(\d+)\]', b['dest'][1])
            if b['path'] and m:
                uses[(m[1], int(m[2]), int(b['path'][-1].split('_I')[-1]))].append(rel)
common = set.intersection(*allrel)
print(len(allrel), 'builds; cells in every build:', len(common))
model = {k: sorted(set.intersection(*l) - common) for k, l in uses.items() if len(l) >= 3}
print(len(uses), 'port/line keys,', len(model), 'with 3+ uses; cell counts', sorted(collections.Counter(len(v) for v in model.values()).items()))
for k in sorted(model)[:16]: print(k, len(uses[k]), model[k][:4])
import m9kaddr as MA
pmap = {('A', i): i for i in range(18)} | {('B', i): 100 + i for i in range(18)}
# two banks: most ports enable in frame -1; ports 2, 5, 8, ... of each operand in frame 0 (their rows overlap a
# neighbour's)
MA.BANKS = {"A": (-1, range(-8, -1)), "B": (0, range(-8, 0))}
MA.bank_of = lambda port: "B" if port % 100 % 3 == 2 else "A"
u2 = collections.defaultdict(list)
for (ab, i, ln), lst in uses.items():
    # minus the cells in every build (multiplier mode, the reader's and register LAB's usual cells)
    u2[(pmap[(ab, i)], ln)] = [{(f, r) for f, r, v in s - common if v == 1} for s in lst]
try:
    mdl = MA.fit(u2)
except SystemExit as e:
    print('fit:', e); mdl = None
if mdl:
    ok = bad = unk = 0
    for (port, line), lst in u2.items():
        c = MA.cells(mdl, port, line)
        if c is None: unk += 1
        elif all(set(c) <= s for s in lst): ok += 1
        else: bad += 1
    print(f'port mux model: {ok} pairs right in every build, {bad} wrong, {unk} unknown; ports {len(mdl["ports"])}, lines {[len(v) for v in mdl["lines"].values()]}')
    # the (port, line) pairs Quartus used in the corpus: a port's mux takes only some of its bank's lines (the mul
    # design's check refused DATAB[4] / DATAB[7] / DATAA[7] from lines of their bank)
    mdl["seen"] = sorted([p_, l_] for p_, l_ in u2)
    json.dump(mdl, open('out/dsp_port.json', 'w'), indent=0)
