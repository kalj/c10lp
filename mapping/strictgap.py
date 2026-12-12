#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Goal C (R4): the fewest unmeasured switches that would connect an LE slot to a LAB in the strict database: a 0-1
search over the normal routing graph (nextpnr/c10lp_arch_gen.py tile_pips, made absolute), certify.Strict-accepted
pips cost 0, the rest 1.  Run directly for a few example pairs; import gap() / graph() for lists of wanted switches."""
import sys, os, json, collections, re
sys.path[:0] = ['nextpnr', 'lib', 'flow', 'mapping']
os.environ.pop('C10LP_STRICT', None)
import c10lp_arch_gen as A, switchmodel as S, router, certify
m = S.Model(); st = certify.Strict(m)
dw = json.load(open('out/limux_dw.json')); nb = router.seen_neighbour_pairs()
labs = {(x, y) for (x, y), _f, _l in A.B.labs()} if hasattr(A, 'B') else None
import basegen as B
labs = {(x, y) for (x, y), _f, _l in B.labs()}
def absn(t, x, y):
    if m_ := re.fullmatch(r'BUF(\d+)', t): return f"LE_BUFFER_X{x}_Y{y}_N0_I{m_[1]}"
    if m_ := re.fullmatch(r'LINE(\d+)', t): return f"LOCAL_INTERCONNECT_X{x}_Y{y}_N0_I{m_[1]}"
    if m_ := re.fullmatch(r'NB([WE])(\d+)', t): return f"LE_BUFFER_X{x - 1 if m_[1] == 'W' else x + 1}_Y{y}_N0_I{m_[2]}"
    if m_ := re.fullmatch(r'R4_(\d+)_(-?\d+)', t): return f"R4_X{x - int(m_[2])}_Y{y}_N0_I{m_[1]}"
    if m_ := re.fullmatch(r'C4_(\d+)_(-?\d+)_(-?\d+)', t): return f"C4_X{x - int(m_[2])}_Y{y - int(m_[3])}_N0_I{m_[1]}"
    return None
def graph(window):
    g = collections.defaultdict(list)
    for (x, y) in sorted(window & labs):
        import stwalk                                    # the shared walk (issue #23)
        for s, d in stwalk.tile(x, y):
            u, v = absn(s, x, y), absn(d, x, y)
            if u and v:
                g[u].append((v, 0 if not st.status(u, v).startswith('not') else 1))
        m.clear_cache()                                  # review P2: the model cached every miss of the walk
    return g
def gap(g, src, dst_lab):
    sx, sy, sl = src
    start = [f"LE_BUFFER_X{sx}_Y{sy}_N0_I{b}" for b in (sl, sl + 1)]
    dist = {s: 0 for s in start}; prev = {}; dq = collections.deque(start); best = None
    while dq:
        u = dq.popleft(); d = dist[u]; pu = S.parse(u)
        if pu[0] == 'LOCAL_INTERCONNECT' and (pu[1], pu[2]) == dst_lab:
            path = [u]
            while path[-1] in prev: path.append(prev[path[-1]])
            path = path[::-1]
            return d, path, [(a, b, st.status(a, b)) for a, b in zip(path, path[1:]) if st.status(a, b).startswith('not')]
        for v, c in g.get(u, ()):
            if v not in dist or dist[v] > d + c:
                dist[v] = d + c; prev[v] = u
                (dq.appendleft if c == 0 else dq.append)(v)
if __name__ == '__main__':
    pairs = [((4, 7, 0), (6, 6)), ((4, 7, 0), (6, 7)), ((6, 7, 0), (5, 7)), ((6, 7, 0), (6, 7))]
    win = {(x, y) for x in range(1, 13) for y in range(1, 14)}
    g = graph(win)
    sh = lambda n: re.sub(r'_N0_I', '.', n.replace('LOCAL_INTERCONNECT', 'LI').replace('LE_BUFFER', 'BUF'))
    for src, dst in pairs:
        r = gap(g, src, dst)
        print(src, '->', dst, ':', 'no path' if r is None else f"{r[0]} unmeasured {[(sh(a), sh(b), w) for a, b, w in r[2]]} | {' > '.join(sh(p) for p in r[1])}")
