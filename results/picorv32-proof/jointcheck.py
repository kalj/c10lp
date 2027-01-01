#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Checks a joint proof of two circuits (#96).  The search that found the relations isn't trusted; this is the part that is.

  jointcheck.py MITER.aag REL.json      exit 0: no output of MITER can ever be 1

MITER: an ASCII AIGER file, every register 0 at the start, every output 1 when the two circuits differ.  REL.json, registers by their index in the latch list:
  never: lists of [register, inverted]; the literals of one list are never all 1 at once
  equal: [a, b]                         the two registers are always equal
  mux:   [g, t, c, e]                   g = c ? t : e
Three things are checked: (1) all relations hold in the start state; (2) from any state where all hold, one clock with any inputs leads to a state where
all hold; (3) where all hold, every output is 0.  (2) and (3) go to ABC as one combinational circuit whose single output must never be 1."""
import json
import re
import subprocess
import sys
import tempfile


def read(f):
    L = open(f).read().split("\n")
    h = L[0].split()
    if h[0] != "aag" or len(h) != 6:
        raise SystemExit("not a plain ASCII AIGER file")
    _m, ni, nl, no, na = map(int, h[1:])
    p = 1
    inp = [int(x) for x in L[p:p + ni]]
    p += ni
    lat = [tuple(map(int, x.split())) for x in L[p:p + nl]]
    p += nl
    if any(len(q) > 2 and q[2] != 0 for q in lat):
        raise SystemExit("a register doesn't start at 0")
    out = [int(x) for x in L[p:p + no]]
    p += no
    return inp, [q[:2] for q in lat], out, [tuple(map(int, x.split())) for x in L[p:p + na]]


def check(miter, rel, limit=3000):
    inp, lat, out, ands = read(miter)
    if set(rel) - {"_about", "never", "equal", "mux"}:
        return False, "unknown kind of relation"
    never, equal, mux = rel["never"], rel["equal"], rel["mux"]
    used = [r for t in never for r, _ in t] + [r for e in equal for r in e] + [r for m in mux for r in m]
    if any(not isinstance(r, int) or not 0 <= r < len(lat) for r in used) or any(len(t) < 1 or any(s not in (0, 1) for _, s in t) for t in never):
        return False, "a relation names no register"
    # (1) the start state: every register 0, so a literal is 1 exactly when it is inverted; equal and mux hold by themselves
    if any(all(s for _, s in t) for t in never):
        return False, "a relation doesn't hold at the start"
    # one circuit: the registers' present values become inputs; the miter's own gates follow unchanged
    top = [max([x >> 1 for a in ands for x in a] + [x >> 1 for x in inp] + [q >> 1 for q, _ in lat] + [0])]
    gates = list(ands)

    def AND(a, b):
        top[0] += 1
        gates.append((2 * top[0], a, b))
        return 2 * top[0]

    def tree(x):
        x = list(x) or [1]
        while len(x) > 1:
            x = [AND(x[i], x[i + 1]) if i + 1 < len(x) else x[i] for i in range(0, len(x), 2)]
        return x[0]

    def same(a, b):
        return AND(AND(a, b) ^ 1, AND(a ^ 1, b ^ 1) ^ 1) ^ 1

    def hold(v):                                         # one literal: all relations hold for the register values v
        x = [tree(v[r] ^ s for r, s in t) ^ 1 for t in never] + [same(v[a], v[b]) for a, b in equal]
        return tree(x + [same(v[g], AND(AND(v[c], v[t]) ^ 1, AND(v[c] ^ 1, v[e]) ^ 1) ^ 1) for g, t, c, e in mux])
    now, nxt = [q for q, _ in lat], [n for _, n in lat]
    bad = AND(hold(now), AND(hold(nxt), tree(o ^ 1 for o in out)) ^ 1)
    ids = {0: 0}
    for x in inp + now:
        ids[x >> 1] = len(ids)
    if len(ids) != len(inp) + len(now) + 1:
        raise SystemExit("an input or register is named twice")
    made = set(ids)
    todo = {o >> 1: (o, a, b) for o, a, b in gates}
    if len(todo) != len(gates) or made & set(todo) or any(o & 1 for o, _, _ in gates):
        raise SystemExit("a gate is defined twice")
    order = []
    st = [bad >> 1]                                      # only what the question needs, in topological order
    path = set()
    while st:
        v = st[-1]
        if v in ids:
            st.pop()
            continue
        if v not in todo:
            raise SystemExit("a gate reads a signal that nothing drives")
        need = [x >> 1 for x in todo[v][1:] if x >> 1 not in ids]
        if need:
            if v in path:
                raise SystemExit("a loop of gates")
            path.add(v)
            st += need
        else:
            ids[v] = len(ids)
            order.append(todo[v])
            st.pop()
    z = lambda x: 2 * ids[x >> 1] + (x & 1)  # noqa: E731
    with tempfile.TemporaryDirectory() as td:
        with open(f"{td}/q.aag", "w") as h:
            n = len(inp) + len(now)
            h.write(f"aag {n + len(order)} {n} 0 1 {len(order)}\n" + "".join(f"{2 * i + 2}\n" for i in range(n)) + f"{z(bad)}\n")
            h.writelines(f"{z(o)} {max(z(a), z(b))} {min(z(a), z(b))}\n" for o, a, b in order)
        r = subprocess.run(["yosys", "-q", "-p", f"read_aiger {td}/q.aag; write_aiger {td}/q.aig"], capture_output=True, text=True)
        if r.returncode:
            return False, "yosys: " + r.stderr[-200:]
        try:
            q = subprocess.run(["yosys-abc", "-c", f"read_aiger {td}/q.aig; print_stats; dsat -C 0 -I 0; print_status"], capture_output=True, text=True,
                               timeout=limit).stdout
        except subprocess.TimeoutExpired:
            return False, "out of time"
    q = re.sub(r"\x1b\[[0-9;]*m", "", q)
    if re.search(r"\bUNSATISFIABLE\b", q) and not re.search(r"(?<!UN)SATISFIABLE|UNDECIDED", q):
        return True, f"{len(never)} never, {len(equal)} equal, {len(mux)} mux; {len(out)} outputs"
    return False, "not proved: " + " ".join(q.split())[-160:]


if __name__ == "__main__":
    ok, why = check(sys.argv[1], json.load(open(sys.argv[2])))
    print("PROVED" if ok else "REFUSED", why)
    sys.exit(0 if ok else 1)
