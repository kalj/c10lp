#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""lib/farrule.py's replication rule (#74, Kepler 2026-12-29): a far flag is a screening result; a flaw needs the
flagged cells confirmed in a fresh run (>= 12 honoured builds, >= 6 controls, set with the hop in >= 90%, in no control).

Fixtures are the counts of benny's runs (research/74, rerun.md and powercheck.txt; the builds stay on benny):
  1. the 18 refuted flaws' old far cells, with the counts of the 146-build rerun: none may become a flaw;
  2. the power check: a truly missing cell at 30 / 30 honoured and 0 / 6 controls, and its weakest flagged case
     (26 / 27, 0 / 6), must become a flaw; the one miss (26 / 30, 0 / 3 controls) is "not measured";
  3. the screening verdict's main verdict is "far flag (to replicate)", not a flaw;
  4. too few builds or controls: not measured, whatever the cells do;
  6. attribution (Kepler on #74, 2026-12-30): a replicated flag is a flaw candidate; it is a flaw only when its cell
     stays with the switch under a different next hop, and a companion when it moves with the next hop (the counts of
     benny's C4 Y0 next-hop test: usual 119 / 119, different 1 / 307)."""
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "lib"))
import farrule as F  # noqa: E402

ok = True


def sets(cells, n_set, n, extra=()):
    """n builds, the cells set in the first n_set of them."""
    return [set(cells) | set(extra) if i < n_set else set(extra) for i in range(n)]


def check(name, cond, got=""):
    global ok
    print(("ok: " if cond else "FAIL: ") + name + ("" if cond else f" ({got})"))
    ok &= bool(cond)


# 1. hop | old far cells | honoured builds with ALL of them / honoured | controls with any / controls  (rerun.md)
REFUTED = [
    ("C4_X0_Y2_N0_I8->LOCAL_INTERCONNECT_X1_Y3_N0_I32", [(68, 44), (69, 45)], 15, 30, 4, 6),
    ("C4_X0_Y4_N0_I5->LOCAL_INTERCONNECT_X1_Y5_N0_I30", [(67, 173), (69, 172)], 19, 30, 4, 6),
    ("LE_BUFFER_X1_Y1_N0_I14->R4_X2_Y1_N0_I5", [(68, 44), (69, 45), (170, 42)], 13, 27, 2, 6),
    ("LE_BUFFER_X1_Y27_N0_I17->C4_X1_Y23_N0_I18", [(105, 1647), (108, 1646)], 12, 30, 2, 6),
    ("LE_BUFFER_X1_Y28_N0_I6->R4_X2_Y28_N0_I1", [(73, 1933)], 6, 28, 1, 4),
    ("LE_BUFFER_X2_Y4_N0_I17->R4_X3_Y4_N0_I10", [(134, 241), (136, 241)], 14, 29, 3, 4),
    ("LE_BUFFER_X2_Y4_N0_I17->R4_X3_Y4_N0_I7", [(134, 280), (136, 280)], 18, 30, 3, 4),
    ("LE_BUFFER_X3_Y1_N0_I19->R4_X4_Y1_N0_I14", [(140, 75), (142, 75)], 14, 27, 4, 6),
    ("LE_BUFFER_X6_Y1_N0_I16->R4_X6_Y1_N0_I10", [(137, 78)], 9, 29, 3, 5),
    ("LE_BUFFER_X8_Y2_N0_I17->R4_X5_Y2_N0_I25", [(312, 146), (314, 147)], 15, 29, 3, 6),
    ("R4_X1_Y1_N0_I23->LOCAL_INTERCONNECT_X1_Y1_N0_I32", [(173, 68), (174, 68)], 9, 23, 1, 2),
    ("R4_X2_Y11_N0_I15->R4_X5_Y11_N0_I14", [(70, 767), (73, 767)], 21, 30, 3, 6),
    ("R4_X2_Y1_N0_I23->LOCAL_INTERCONNECT_X3_Y1_N0_I20", [(210, 75), (212, 75)], 17, 30, 2, 5),
    ("R4_X2_Y1_N0_I6->LOCAL_INTERCONNECT_X3_Y1_N0_I21", [(68, 44), (69, 45)], 14, 26, 4, 5),
    ("R4_X2_Y2_N0_I30->C4_X1_Y3_N0_I10", [(208, 162), (209, 162)], 20, 30, 2, 6),
    ("R4_X30_Y28_N0_I7->LOCAL_INTERCONNECT_X31_Y28_N0_I33", [(1599, 1975), (1602, 1974)], 1, 28, 1, 5),
    ("R4_X34_Y20_N0_I14->R4_X37_Y20_N0_I15", [(1705, 1389)], 7, 30, 1, 6),
    ("R4_X7_Y1_N0_I31->R4_X3_Y1_N0_I30", [(416, 51)], 19, 29, 6, 6),
]
bad = []
for hop, cells, h, n, k, m in REFUTED:
    v, _ = F.replicate(cells, sets(cells, h, n), sets(cells, k, m))
    if v == F.CANDIDATE:
        bad.append(hop)
check(f"the {len(REFUTED)} refuted flaws' old far cells at the rerun's counts: none becomes a flaw", not bad, bad)
# 2. the power check
c = [(72, 74, 7)]
v, d = F.replicate(c, sets(c, 30, 30), sets(c, 0, 6))
check("a truly missing cell at 30 / 30 honoured, 0 / 6 controls: a flaw", v == F.CANDIDATE, v)
v, _ = F.replicate(c, sets(c, 26, 27), sets(c, 0, 6))
check("the weakest flagged power-check case (26 / 27, 0 / 6): a flaw", v == F.CANDIDATE, v)
v, _ = F.replicate(c, sets(c, 26, 30), sets(c, 0, 3))
check("the power check's one miss (26 / 30, 0 / 3 controls): not measured", v == F.REP_TOO_FEW, v)
v, _ = F.replicate(c, sets(c, 26, 30), sets(c, 0, 6))
check("87% of honoured builds with 6 controls: not replicated (below 90%)", v == F.NOT_REPLICATED, v)
v, _ = F.replicate(c, sets(c, 30, 30), sets(c, 1, 6))
check("set in every honoured build and in one control: not replicated", v == F.NOT_REPLICATED, v)
# several flagged cells, one real: a flaw, and the detail names which
two = [(1, 1), (2, 2)]
v, d = F.replicate(two, [{(1, 1)} | ({(2, 2)} if i < 6 else set()) for i in range(12)], [set() for _ in range(6)])
check("two flagged cells, one of them real: a flaw; the detail tells them apart",
      v == F.CANDIDATE and d[(1, 1)][0] == 12 and d[(2, 2)][0] == 6, (v, d))
# 3. the screening verdict
fv = F.verdict([{(9, 9)}] * 6, [set(), set()], set())
check("screening: a cell in 6 / 6 honoured builds and 0 / 2 controls is a far flag, not a flaw",
      fv == F.LACKS and F.blocks_confirmation(fv) == F.FLAG and "flaw" not in F.FLAG and "lacks" not in F.FLAG, (fv, F.blocks_confirmation(fv)))
# 4. too few
v, _ = F.replicate(c, sets(c, 11, 11), sets(c, 0, 6))
check("11 honoured builds: not measured", v == F.REP_TOO_FEW, v)
# 5. checks/far74/replicate.py on records: one real flag, one chance flag, one hop missing from the fresh run
sys.path.insert(0, os.path.join(HERE, "checks", "far74"))
import replicate as R  # noqa: E402


def rec(real, chance, n, m, share):
    return {"A->B": {"far verdict": F.LACKS if n == 6 else F.REFUTED, "far set (builds)": [[real, (5, 5)]] * n,
                     "far set (controls)": [[(5, 5)] if i else [] for i in range(m)]},
            "C->D": {"far verdict": F.LACKS if n == 6 else F.REFUTED,
                     "far set (builds)": [[chance] if i < share * n else [] for i in range(n)],
                     "far set (controls)": [[chance] if (i < m // 2 and n != 6) else [] for i in range(m)]}}


scr = rec((1, 1), (2, 2), 6, 2, 1.0)
scr["E->F"] = {"far verdict": F.LACKS, "far set (builds)": [[(3, 3)]] * 6, "far set (controls)": [[], []]}
r = R.run([scr], [rec((1, 1), (2, 2), 12, 6, 0.5)])
check("records: the real flag replicates, the chance flag does not, the hop absent from the fresh run is not measured",
      r["flags"]["A->B"]["verdict"] == F.CANDIDATE and r["flags"]["C->D"]["verdict"] == F.NOT_REPLICATED
      and r["flags"]["E->F"]["verdict"] == F.REP_TOO_FEW and "(5, 5)" not in r["flags"]["A->B"]["cells"], r)
r = R.run([scr], [rec((1, 1), (2, 2), 6, 3, 0.5), rec((1, 1), (2, 2), 6, 3, 0.5)])
check("records: two fresh files are pooled (6 + 6 builds, 3 + 3 controls)", r["flags"]["A->B"]["verdict"] == F.CANDIDATE, r["counts"])
# 6. attribution
check("a replicated flag is a candidate, not a flaw", "candidate" in F.CANDIDATE and F.CANDIDATE != F.FLAW
      and F.REPLICATED_OLD != F.FLAW)
v, d = F.attribute(c, sets(c, 0, 8), sets(c, 3, 3))
check("cell clear in 8 / 8 builds with another next hop, set in 3 / 3 usual: a companion", v == F.COMPANION, (v, d))
v, _ = F.attribute(c, sets(c, 1, 8), sets(c, 3, 3))
check("the test's one exception (set in 1 of 8 other builds, a context net on the line): still a companion", v == F.COMPANION, v)
v, _ = F.attribute(c, sets(c, 1, 307), sets(c, 119, 119))
check("the pooled C4 Y0 counts (1 / 307 other, 119 / 119 usual): a companion", v == F.COMPANION, v)
v, _ = F.attribute(c, sets(c, 8, 8), sets(c, 3, 3))
check("cell set in 8 / 8 builds with another next hop: it stays with the switch, a flaw", v == F.FLAW, v)
v, _ = F.attribute(c, sets(c, 3, 3), [])
check("3 / 3 other builds and no usual builds: a flaw (the minimum)", v == F.FLAW, v)
v, _ = F.attribute(c, sets(c, 2, 2), sets(c, 3, 3))
check("2 builds with another next hop: not measured", v == F.ATTR_TOO_FEW, v)
v, _ = F.attribute(c, sets(c, 4, 8), sets(c, 3, 3))
check("set in half of the other builds: undecided", v == F.ATTR_UNDECIDED, v)
v, _ = F.attribute(c, sets(c, 0, 8), sets(c, 1, 3))
check("clear with another next hop but not reproduced with the usual one: undecided", v == F.ATTR_UNDECIDED, v)
v, d = F.attribute(two, [{(1, 1)} for _ in range(6)], [{(1, 1), (2, 2)} for _ in range(3)])
check("two cells, one stays and one moves: a flaw, and the detail tells them apart",
      v == F.FLAW and d[(1, 1)][0] == 6 and d[(2, 2)][0] == 0, (v, d))
print("PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)
