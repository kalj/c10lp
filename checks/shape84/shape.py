"""Shape keys for a switch, from the list of switches that exist alone (no bitstream, no code table).
A wire's shape: where it really taps LABs (its reach, from the list), and what lies under and next to it."""
import json, re, collections, sys
PR = re.compile(r'(.+)_X(\d+)_Y(\d+)_N0_I(\d+)$')
MEM, MUL = {13, 25}, {18, 34}                    # columns without LOCAL_INTERCONNECT targets in the list
SPINE = {(12, 13), (29, 30)}                     # clock spines lie between these columns (RESEARCH_LOG 2026-12-03/06)
AXIS = {'R4': 0, 'R24': 0, 'C4': 1, 'C16': 1}

def load(path):
    ex = json.load(open(path))['by_key']
    pips = {}                                    # (sk, si, sx, sy, tk, ti, tx, ty) -> class
    for k, ps in ex.items():
        a = k.split('|')
        for x, y in ps:
            pips[(a[0], int(a[1]), x + int(a[2]), y + int(a[3]), a[4], int(a[5]), x, y)] = k
    return pips

class Geo:
    def __init__(self, pips):
        self.tiles = {(p[6], p[7]) for p in pips if p[4] == 'LOCAL_INTERCONNECT'}
        reach = collections.defaultdict(set)     # wire -> LAB tiles it taps or is driven from
        self.fanin = collections.defaultdict(set)
        for p in pips:
            s, t = p[:4], p[4:]
            self.fanin[t].add((s[0], s[1], s[2] - t[2], s[3] - t[3]))
            if t[0] == 'LOCAL_INTERCONNECT' and s[0] in AXIS: reach[s].add((t[2], t[3]))
            if s[0] == 'LE_BUFFER' and t[0] in AXIS: reach[t].add((s[2], s[3]))
        self.reach = reach
        nom = collections.defaultdict(collections.Counter)
        for w, r in reach.items():
            a = AXIS[w[0]]; v = [q[a] - w[2 + a] for q in r]
            nom[w[0], w[1]][min(v), max(v)] += 1
        self.nom = {k: c.most_common(1)[0][0] for k, c in nom.items()}
    def tok(self, x, y):
        if (x, y) in self.tiles: return 'L'
        if x in MEM: return 'M'
        if x in MUL: return 'D'
        if x <= 0 or x >= 41 or y <= 0 or y >= 29: return 'E'
        return 'H'                               # inside the grid, no LAB: the hole
    def wire(self, w):
        """(clipped reach relative to the name, what lies under the nominal reach and one step beyond)"""
        k, i, x, y = w
        if k not in AXIS:
            return (self.tok(x - 1, y) + self.tok(x, y) + self.tok(x + 1, y) + ('P' if (x - 1, x) in SPINE or (x, x + 1) in SPINE else ''),)
        a = AXIS[k]; r = self.reach.get(w)
        ext = None
        if r:
            v = [q[a] - (x, y)[a] for q in r]; ext = (min(v), max(v))
        lo, hi = self.nom.get((k, i), ext or (0, 0))
        s = ''
        for d in range(lo - 1, hi + 2):
            q = (x + d, y) if a == 0 else (x, y + d)
            s += self.tok(*q)
            if a == 0 and (x + d, x + d + 1) in SPINE and d <= hi: s += 'P'
        if a == 1:                               # a vertical wire: what lies left and right of its column
            s += '|' + self.tok(x - 1, y) + self.tok(x + 1, y) + ('P' if (x, x + 1) in SPINE else 'p' if (x - 1, x) in SPINE else '')
        return (ext == (lo, hi) or ext, s)
    def key(self, p, what='shape'):
        s, t = p[:4], p[4:]
        turn = (s[0], s[1], s[2] - t[2], s[3] - t[3], t[0], t[1])
        if what == 'shape': return turn, self.wire(s), self.wire(t)
        if what == 'fanin': return turn, frozenset(self.fanin[t])
        return turn, self.wire(s), self.wire(t), frozenset(self.fanin[t])

def pip(h):
    u, v = h.split('->'); a = PR.match(u).groups(); b = PR.match(v).groups()
    return (a[0], int(a[3]), int(a[1]), int(a[2]), b[0], int(b[3]), int(b[1]), int(b[2]))
