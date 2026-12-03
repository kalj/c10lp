#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Neighbour links (R3): per position class, the source sides / LE slots from which an accepted line select of the
class is reachable in 2 hops (the anchor fit of muxenum.py neighbours: an exact background) -> out/nb_combos.json,
for MUXENUM_NB_COMBOS.  The combos are the same for every target of a class."""
import sys, json, os, collections
sys.path[:0] = ['mapping', 'lib', 'flow', 'hwtests']
import muxenum as M, switchmodel as S, muxanalyse as MA
from concurrent.futures import ProcessPoolExecutor
m = S.Model(); lg = json.load(open('out/legality.json')); cls = json.load(open('out/measured_class.json'))
labs = {(x, y) for (x, y), _f, _l in M.B.labs()}
def combos(t):
    c = MA.pclass(*t); keys = [k for k in cls if k.endswith('|' + c) and k.split('|')[0] in ('R4', 'C4')]; out = []
    for slot in range(0, 32, 2):
        for side in (-1, 1):
            if (t[0] + side, t[1]) not in labs: continue
            for k_ in keys:
                kind, idx, dx, dy, ln, _ = k_.split('|')
                w = f"{kind}_X{t[0] + int(dx)}_Y{t[1] + int(dy)}_N0_I{idx}"
                if M.prefix(m, lg, [f"LE_BUFFER_X{t[0] + side}_Y{t[1]}_N0_I{slot + j}" for j in (0, 1)], w, set(), depth=2):
                    out.append([side, slot]); break
    return c, out
if __name__ == '__main__':
    reps = {}
    for t in sorted(labs, key=lambda p: (abs(p[0] - 20) + abs(p[1] - 14))):
        if 3 <= t[0] <= 38 and 3 <= t[1] <= 26 and (t[0] - 1, t[1]) in labs and (t[0] + 1, t[1]) in labs:
            reps.setdefault(MA.pclass(*t), t)
    with ProcessPoolExecutor(10) as ex:
        res = dict(ex.map(combos, reps.values()))
    json.dump(res, open('out/nb_combos.json', 'w'))
    print(len(res), 'classes;', sum(1 for v in res.values() if v), 'with anchored combos; total combos', sum(len(v) for v in res.values()))
