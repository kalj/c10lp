#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Seeded-fault controls for own_design.py (#77), on synthetic builds: clean builds give nothing; a cleared code bit,
a stray bit, a PIP with a far bit its code lacks (the shape of #102's flaws), and a bit the table gives to two
destinations are each reported, and the shared-bit verdict names the true owner."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import own_design as D  # noqa: E402

F = frozenset
code = {f"R4_X{x}_Y5_N0_I3->LOCAL_INTERCONNECT_X{x}_Y5_N0_I7": F({(x * 10, 1, 0), (x * 10, 2, 0)}) for x in range(3, 12)}
code.update({f"C4_X{x}_Y4_N0_I1->R4_X{x}_Y5_N0_I3": F({(x * 10 + 5, 1, 1), (x * 10 + 5, 2, 1)}) for x in range(3, 12)})
cert = {p: True for p in code}
P = sorted(code)
ok = True


def build(name, pips, extra=(), drop=()):
    sb = set()
    for p in pips:
        sb |= code[p]
    return {"build": name, "pips": pips, "set_bits": [list(b) for b in (sb | set(extra)) - set(drop)]}


def check(name, cond, detail=""):
    global ok
    print(("ok: " if cond else "FAIL: ") + name + ("" if cond else f" {detail}"))
    ok &= bool(cond)


clean = [build(f"b{i}", [P[i], P[i + 9], P[(i + 3) % 9]]) for i in range(9)]
r = D.run(code, cert, clean)
c = r["counts"]
check("clean builds: nothing missing, unowned, double; no candidates",
      not c["D1 missing (pip, bit) pairs"] and not c["D2 unowned bits"] and not c["A1 candidate missing bits"]
      and not c["D3 bits set and doubly owned"], c)
r = D.run(code, cert, clean + [build("x", [P[0]], drop=[next(iter(code[P[0]]))])])
check("a code bit cleared in one build: D1", r["counts"]["D1 missing (pip, bit) pairs"] == 1 and r["D1 missing"][0]["pip"] == P[0])
r = D.run(code, cert, clean + [build("x", [P[0]], extra=[(9999, 9, 9)])])
check("a stray set bit: D2, in nobody's code", r["counts"]["D2 unowned, in nobody's code"] == 1)
r = D.run(code, cert, clean + [build("x", [P[0]], extra=[next(iter(code[P[5]]))])])
check("a set bit of a PIP that is off: D2, off-owner", r["counts"]["D2 unowned, owned in the table by a PIP that is off"] == 1)
# the #102 shape: P[4] always comes with a far bit its code lacks; other builds never set it
far = (7777, 3, 2)
bl = [build(f"f{i}", [P[4], P[(i + 5) % 9 + 9]], extra=[far]) for i in range(4)] + clean[:3] + clean[5:]
r = D.run(code, cert, bl)
got = [x for x in r["A1 candidates"] if x["pip"] == P[4] and tuple(x["bit"]) == far]
check("a PIP with a far bit its code lacks: A1 names the PIP and the bit", len(got) == 1 and got[0]["builds"] == 4 and got[0]["of builds with the pip"] == 5, r["A1 candidates"][:3])
# an uncoded PIP that always travels with a coded one: its bits are put down to it, and are no candidate on the coded PIP
unc = "R24_X1_Y1_N0_I0->C4_X9_Y9_N0_I1"
bl2 = [dict(build(f"u{i}", [P[6], P[(i + 1) % 5 + 9]], extra=[(8888, 1, 1)]), pips=[P[6], P[(i + 1) % 5 + 9], unc]) for i in range(4)]
r = D.run(code, cert, bl2 + clean[:2])
check("a bit that travels with an uncoded PIP: put down to it, no candidate on its coded companion",
      r["counts"].get("A1 bits explained by an uncoded PIP") == 1 and not r["A1 candidates"]
      and r["A1 uncoded PIPs (bits put down to them)"].get(unc) == 1, r["counts"])
# a filtered build: D1 is skipped
r = D.run(code, cert, [dict(build("x", [P[0]], drop=[next(iter(code[P[0]]))]), filtered=True)])
check("a build with filtered set bits: D1 skipped", r["counts"]["D1 missing (pip, bit) pairs"] == 0)
# control for A1: the same bit also set in a build without the PIP is not a candidate
r = D.run(code, cert, bl + [build("y", [P[1]], extra=[far])])
check("the same bit also set without the PIP: no A1 candidate", not [x for x in r["A1 candidates"] if tuple(x["bit"]) == far])
# a shared bit: the table gives bit s to A (true owner) and to B (wrongly); builds with B alone leave it clear
s = (5555, 5, 5)
code2 = dict(code)
A, B = P[2], P[11]
code2[A] = code[A] | {s}
code2[B] = code[B] | {s}
bl = []
for i in range(3):
    sb = set(code2[A])
    bl.append({"build": f"a{i}", "pips": [A], "set_bits": [list(b) for b in sb]})
    bl.append({"build": f"c{i}", "pips": [B], "set_bits": [list(b) for b in code[B]]})       # B alone: s clear
r = D.run(code2, {p: True for p in code2}, bl)
v = [x for x in r["A2 shared-bit verdicts"] if tuple(x["bit"]) == s]
good = v and {(sd["destination"], sd["alone, bit set"], sd["alone, bit clear"]) for sd in v[0]["sides"]} == \
    {(A.split("->")[1], 3, 0), (B.split("->")[1], 0, 3)}
check("a bit given to two destinations: the verdict shows it set with A alone, clear with B alone", good, v)
check("... and B's claim shows as D1 (missing)", any(m["pip"] == B and tuple(m["bit"]) == s for m in r["D1 missing"]))
print("PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)
