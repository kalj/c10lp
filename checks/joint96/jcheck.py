#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Independent check of a joint proof (Kepler, #96), written from the stated format only:
an ASCII AIGER file whose outputs say "the two sides differ", registers all 0 at power-up, and relations between registers
  never: lists of [register, inverted]: the literals of one list are never all 1 at once
  equal: [a, b]: always equal;   mux: [g, t, c, e]: g = c ? t : e
Proven if (1) the relations hold with every register 0, and (2) no state and input exist where the relations hold and, one clock later,
a relation fails or now an output is 1.  Direct CNF, CaDiCaL.  Usage: jcheck.py circuit.aag rel.json [drop=<kind>:<index>]"""
import sys, json
from pysat.solvers import Cadical153

def fail(why): raise SystemExit('refused: ' + why)

def read(f):
    L = open(f).read().split("\n"); h = L[0].split(); assert h[0] == "aag"
    M, I, Lt, O, A = map(int, h[1:6]); p = 1
    inp = [int(L[p + i]) for i in range(I)]; p += I
    lat = []
    for i in range(Lt):
        t = L[p + i].split(); assert len(t) == 2 or t[2] == "0", "a register that doesn't start at 0"
        lat.append((int(t[0]), int(t[1])))
    p += Lt
    out = [int(L[p + i]) for i in range(O)]; p += O
    ands = [tuple(map(int, L[p + i].split())) for i in range(A)]
    assert len(set(inp) | {q for q, _ in lat} | {o for o, _, _ in ands}) == I + Lt + A, "a signal defined twice"
    assert all(x % 2 == 0 for x in inp) and all(q % 2 == 0 for q, _ in lat) and all(o % 2 == 0 for o, _, _ in ands)
    d = {o: (a & ~1, b & ~1) for o, a, b in ands}; state = {}      # no loops among the gates: a loop could make the clauses contradict each other
    for r in d:
        st = [r]
        while st:
            v = st[-1]
            if v not in d or state.get(v) == 2: st.pop(); continue
            if state.get(v) is None:
                state[v] = 1; st += [x for x in d[v] if x in d and state.get(x) != 2 and not (state.get(x) == 1 and fail("a loop among the gates"))]
            else: state[v] = 2; st.pop()
    known = set(inp) | {q for q, _ in lat} | set(d) | {0}
    assert all(x & ~1 in known for o, a, b in ands for x in (a, b)) and all(x & ~1 in known for _, x in lat) and all(o & ~1 in known for o in out), "an undefined signal"
    return inp, lat, out, ands

def main(f, relf, drop=None):
    inp, lat, out, ands = read(f); rel = json.load(open(relf))
    assert set(rel) <= {"_about", "never", "equal", "mux"}
    never, equal, mux = [list(x) for x in (rel["never"], rel["equal"], rel["mux"])]
    if drop:
        k, i = drop.split(":"); {"never": never, "equal": equal, "mux": mux}[k].pop(int(i))
    n = len(lat)
    assert all(0 <= r < n for t in never for r, _ in t) and all(0 <= r < n for e in equal for r in e) and all(0 <= r < n for m in mux for r in m)
    assert out, "nothing is compared"
    # (1) start: all registers 0
    for t in never:
        if all(s == 1 for _, s in t): return False, "a never-relation fails at the start"
    # equal: 0 = 0; mux: 0 = c ? 0 : 0
    # (2) step.  variable of aiger literal x: x//2 + 1 (variable 0 of aiger is the constant 0)
    S = Cadical153(); nv = [max([x // 2 for x in inp] + [q // 2 for q, _ in lat] + [o // 2 for o, _, _ in ands]) + 2]
    lit = lambda x: (x // 2 + 1) * (-1 if x & 1 else 1)
    S.add_clause([-1])                                     # the constant
    for o, a, b in ands:
        S.add_clause([-lit(o), lit(a)]); S.add_clause([-lit(o), lit(b)]); S.add_clause([lit(o), -lit(a), -lit(b)])
    now = [lit(q) for q, _ in lat]; nxt = [lit(x) for _, x in lat]
    def new(): nv[0] += 1; return nv[0]
    bad = []                                               # literals: "this fails one clock later"
    for t in never:
        S.add_clause([-(now[r] * (-1 if s else 1)) for r, s in t])
        b = new(); bad.append(b)
        for r, s in t: S.add_clause([-b, nxt[r] * (-1 if s else 1)])
    for a, b_ in equal:
        S.add_clause([-now[a], now[b_]]); S.add_clause([now[a], -now[b_]])
        b = new(); bad.append(b); S.add_clause([-b, nxt[a], nxt[b_]]); S.add_clause([-b, -nxt[a], -nxt[b_]])
    for g, t, c, e in mux:
        for V, hard in ((now, True), (nxt, False)):
            if hard:
                S.add_clause([-V[c], -V[g], V[t]]); S.add_clause([-V[c], V[g], -V[t]]); S.add_clause([V[c], -V[g], V[e]]); S.add_clause([V[c], V[g], -V[e]])
            else:
                b1 = new(); b2 = new(); bad += [b1, b2]    # b1: c and g != t;  b2: not c and g != e
                S.add_clause([-b1, V[c]]); S.add_clause([-b1, V[g], V[t]]); S.add_clause([-b1, -V[g], -V[t]])
                S.add_clause([-b2, -V[c]]); S.add_clause([-b2, V[g], V[e]]); S.add_clause([-b2, -V[g], -V[e]])
    bad += [lit(o) for o in out]                           # an output is 1 now, in a state that keeps the relations
    if not S.solve(): fail('the relations can never all hold: nothing would be proven')
    S.add_clause(bad)
    r = S.solve()
    return (not r), f"{len(never)} never, {len(equal)} equal, {len(mux)} mux, {len(out)} outputs, {len(lat)} registers, {len(ands)} gates: " + ("no counter-example" if not r else "a counter-example exists")

if __name__ == "__main__":
    print(*main(sys.argv[1], sys.argv[2], *(a.split("=")[1] for a in sys.argv[3:])))
