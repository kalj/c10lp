#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Goal C (R4): sample source / target pairs in a core region and count the unmeasured switches on their cheapest
paths (mapping/strictgap.py): which switches would open the most strict routes."""
import sys, re, random, collections, json, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from strictgap import *
import muxanalyse as MA
X0, X1, Y0, Y1 = 4, 22, 3, 14
g = graph({(x, y) for x in range(X0 - 4, X1 + 5) for y in range(Y0 - 5, Y1 + 6)})
rnd = random.Random(7)
L = sorted(t for t in labs if X0 <= t[0] <= X1 and Y0 <= t[1] <= Y1)
cnt = collections.Counter(); kinds = collections.Counter(); costs = collections.Counter(); keyof = {}
for _ in range(400):
    s = rnd.choice(L); sl = 2 * rnd.randrange(16)
    d = rnd.choice([t for t in L if 0 < abs(t[0] - s[0]) + abs(t[1] - s[1]) <= 5])
    r = gap(g, (s[0], s[1], sl), d)
    if r is None: costs['no path'] += 1; continue
    costs[r[0]] += 1
    for a, b, _w in r[2]:
        pa, pb = S.parse(a), S.parse(b)
        if pa[0] == 'LE_BUFFER' and pb[0] in ('R4', 'C4'):
            k = f"drv|{pa[3]}|{pb[0]}|{pb[3]}|{pb[1] - pa[1]}|{pb[2] - pa[2]}|{MA.pclass(pa[1], pa[2])}"
        elif pb[0] == 'LOCAL_INTERCONNECT':
            k = f"sel|{MA.relkey(a, b)}|{MA.pclass(pb[1], pb[2])}"
        else:
            k = f"turn|{pa[0]}>{pb[0]}|{a}->{b}"
        cnt[k] += 1; kinds[k.split('|')[0] + ('/nb' if pa[0] == 'LE_BUFFER' and pb[0] == 'LOCAL_INTERCONNECT' else '')] += 1
print('unmeasured hops per connection:', dict(sorted(costs.items(), key=str)))
print('by kind:', dict(kinds))
print('distinct keys:', len(cnt), '; top 20 cover', sum(v for _k, v in cnt.most_common(20)), 'of', sum(cnt.values()))
for k, v in cnt.most_common(8): print(' ', v, k)
json.dump(cnt, open(os.path.join(os.environ.get("CLAUDE_JOB_DIR", "out"), "gapkeys.json"), 'w'))
