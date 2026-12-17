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
from tilenames import absn  # noqa: E402,F401  (one definition, lib/tilenames.py)
def _graph_part(xys):
    import stwalk                                        # the shared walk (issue #23)
    out = []
    for (x, y) in xys:
        for s, d in stwalk.tile(x, y):
            u, v = absn(s, x, y), absn(d, x, y)
            if u and v:
                out.append((u, v, 0 if not st.status(u, v).startswith('not') else 1))
        m.clear_cache()                                  # review P2: the model cached every miss of the walk
    return out
def graph(window, jobs=None):
    """u -> [(v, 0 certified / 1 not)] over the LABs of window.  jobs (default C10LP_PLAN_JOBS, else 1): LAB chunks in
    a fork pool (#61: the fuzz planner spent ~80 s here on one core; the walk is filled first, in parallel too)."""
    xys = sorted(window & labs)
    jobs = int(jobs or os.environ.get('C10LP_PLAN_JOBS', '1'))
    g = collections.defaultdict(list)
    if jobs > 1 and len(xys) > jobs:
        import stwalk, multiprocessing as mp
        stwalk.fill(xys, True, jobs)
        n_ = -(-len(xys) // (jobs * 4))                 # contiguous chunks, joined in order: the serial result exactly
        chunks = [xys[i:i + n_] for i in range(0, len(xys), n_)]
        with mp.get_context('fork').Pool(jobs) as pool:
            parts = pool.map(_graph_part, chunks)
        for part in parts:
            for u, v, c in part:
                g[u].append((v, c))
        return g
    for u, v, c in _graph_part(xys):
        g[u].append((v, c))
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
