#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#74 (2026-12-31): ghost switches.  The model can give one code to two switches from the same source into different wires;
a decoded file then shows both, and only the one whose wire leads on is real.
  1. mapping/valexist.py doesn't count a switch into a wire that nothing leaves;
  2. the three ghosts found are refused, and would be certified if they were taken as shown to exist (so 1 is what
     refuses them);
  3. no certified switch lacking a route of its own in Quartus's route records (out/exists_hops.json.gz "routed") shares its whole code with another switch from the same
     source into a different wire that is shown to exist."""
import collections
import gzip
import json
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping")]
os.environ["C10LP_GOALD"] = "1"
import certify as C  # noqa: E402
import switchmodel as S  # noqa: E402
import valexist as V  # noqa: E402

ok = True


def check(name, cond, info=""):
    global ok
    ok &= bool(cond)
    print(("ok:   " if cond else "FAIL: ") + name + ("" if cond else f"  {info}"))


d = ["LE_BUFFER_X5_Y4_N0_I31->C4_X5_Y0_N0_I45", "LE_BUFFER_X5_Y4_N0_I31->C4_X5_Y0_N0_I23",
     "C4_X5_Y0_N0_I45->LOCAL_INTERCONNECT_X6_Y0_N0_I16"]
check("a switch into a wire that nothing leaves isn't evidence, the others are", V.leads_on(d) == {d[0], d[2]}, V.leads_on(d))
e = d + ["R4_X3_Y4_N0_I5->C4_X5_Y0_N0_I45"]
check("a wire read with two drivers is evidence for neither", V.leads_on(e) == {d[2]}, V.leads_on(e))
e = ["C4_X5_Y0_N0_I45->LOCAL_INTERCONNECT_X6_Y0_N0_I16"]
check("a switch from a wire that nothing drives isn't evidence", V.leads_on(e) == set(), V.leads_on(e))

m = S.Model()
st = C.Strict(m)
G = ["LE_BUFFER_X5_Y4_N0_I31->C4_X5_Y0_N0_I23", "LE_BUFFER_X7_Y5_N0_I30->C4_X6_Y1_N0_I23",
     "LE_BUFFER_X7_Y4_N0_I30->C4_X6_Y0_N0_I22"]
got = [st.status(*g.split("->")) for g in G]
check("the three ghosts are refused", all(t.startswith("not") for t in got), got)
real = C.Strict.exact_exists()
SETS = {n: getattr(C.Strict, n) for n in ("_EXACT", "_OBSERVED", "_VALIDATED")}      # the decoded evidence feeds all three


def believe(extra):
    for n, x in SETS.items():
        setattr(C.Strict, n, x | extra)


believe(set(G))
got = [st.status(*g.split("->")) for g in G]
believe(set())
check("control: taken as shown to exist, all three would be certified", not any(t.startswith("not") for t in got), got)

routed = set(json.load(gzip.open(os.path.join(HERE, "out", "exists_hops.json.gz"), "rt"))["routed"])


def ghosts(known):
    """Certified by nothing but decoded designs, with a twin."""
    by = collections.defaultdict(list)
    for h in known:
        by[h.split("->")[0]].append(h)
    out = []
    for h in known - routed:
        u, v = h.split("->")
        c = m.bits(u, v)
        if not c or st.status(u, v).startswith("not"):
            continue
        c = set(map(tuple, c))
        out += [(h, o) for o in by[u] if o.split("->")[1] != v and set(map(tuple, m.bits(*o.split("->")) or ())) == c]
    return out


g = ghosts(real)
check(f"no certified switch without a route of its own ({len(real - routed)} looked at) shares its code with a twin", not g, g[:3])
believe(set(G))
g = {h for h, _o in ghosts(real | set(G))}
believe(set())
check("control: the scan finds the three", g == set(G), g)
print("PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)
