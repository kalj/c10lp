#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""M8: the M9K's fixed cells as a 512 x 9 ROM and its clock input (romx: vs romxk: corpus builds).

  m9kclk.py        -> out/m9k_fixed.json
"""
import os
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import json, glob, collections, re, sys, os
sys.path[:0] = ['lib', 'flow', 'mapping']
import basegen as B, routemap as R, xdev, lutpos
import numpy as np
L = list(B.labs()); anc = {y: l0 for (_x, y), _f, l0 in L}; col = {x: R._col_frame(x) for x in range(42)}
base = open('out/lo_quartus_0000.rbf', 'rb').read()
F0 = {13: col[14] - 300, 25: col[26] - 300}
bz = np.unpackbits(np.frombuffer(base[32:], dtype=np.uint8), bitorder='little')
def rel(name, sx, sy):
    bb = np.unpackbits(np.frombuffer(xdev.load('out', name)[32:], dtype=np.uint8), bitorder='little')
    out = set()
    for i in np.nonzero(bb != bz)[0]:
        byte, b = divmod(int(i), 8); fr, by = divmod(byte, 255)
        if fr < 37 or by >= 253: continue
        out.add((fr - F0[sx], by + lutpos.PLANE_START[b] - anc[sy], int(bb[i])))
    return out
def sets(pat, want):
    res = []
    for f in sorted(xdev.bglob('out', f'c10_016__{pat}-*.rcfroutes.json')):
        name = os.path.basename(f)[:-len('.rcfroutes.json')]
        sx, sy = map(int, re.search(r'-X(\d+)_Y(\d+)', name).groups())
        paths = [b['path'] for bl in json.load(open(f))['nets'].values() for b in bl if b['dest'][1] == 'CLK0']
        if want(paths): res.append(((sx, sy), rel(name, sx, sy)))
    return res
k5 = sets('romxk', lambda ps: any(p and p[-1].endswith('_I5') and 'BLK_CLK_BUF' in p[-1] for p in ps))
rx = sets('romx', lambda ps: True)[:300]
ck = set.intersection(*(s for _p, s in k5)); cx = set.intersection(*(s for _p, s in rx))
print(len(k5), 'romxk I5 builds;', len(rx), 'romx builds')
print('in every global-clock build, not every romx build:', sorted(c for c in ck - cx if -40 <= c[0] <= 300))
print('in every romx build, not every global one:', sorted(c for c in cx - ck if -40 <= c[0] <= 300))
print('all frames, global-only:', sorted(ck - cx)); print('romxk common has (1,-29,0)?', (1, -29, 0) in ck, '(3,-32,0)?', (3, -32, 0) in ck)
# ROM 512 x 9 mode: in every romx build, outside the contents (frames 14..267 from the column start, m9kpatch's F = +14)
mode = sorted(c for c in cx if not 14 <= c[0] < 270 and c != (3, -32, 0))   # contents: frames 14..269
json.dump({"about": "M8 (m9kclk.py): cells of an M9K used as a 512 x 9 ROM, relative to the M9K column's first frame "
                    "(f0 of the next LAB column - 300) and the row anchor; [frame, row, value]. rom512x9: in every "
                    "romx: build (outside the contents, frames 14..269); clk_global: CLK0 from the row clock via LAB_CLK I5 / "
                    "BLK_CLK_BUF I5 (every romxk: build with that path); clk_local: CLK0 from a local line via "
                    "M4K_LEFT_CONTROL_INPUT also clears this cell",
           "rom512x9": [list(c) for c in mode], "clk_global": [[-10, -34, 1]], "clk_local": [[3, -32, 0]]},
          open('out/m9k_fixed.json', 'w'), indent=0)
print('rom512x9 cells', len(mode), mode)
