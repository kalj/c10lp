#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""docs/VALIDATION.md from the committed validation results (out/strictval_*.json, out/xcheck_rechecks.json,
out/c3set*.json), so every headline number can be reproduced (external review 2026-12-11, V4).

Per batch: designs, certified, bit-identical at the first cross-check, unverified (the cross-check didn't run) and
false certificates, in the order the files were finished; each false certificate with its cause and fix as recorded in
RESEARCH_LOG.md.  The headline counts only batches finished after the last fix to the certification rules.
  valsummary.py            -> docs/VALIDATION.md
"""
import datetime
import glob
import gzip
import json
import os
import subprocess

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(HERE, "out")
# the last change to the certification rules before the release: constant-input LUTs refused (rd45093)
LAST_FIX = datetime.datetime(2026, 12, 9, 16, 45)
# batches run on tables other than the released ones (documented, not in the headline)
OTHER_TABLES = {"strictval_big15b": "the line-select round's tables (not released)",
                "strictval_d2ena": "option A's tables (not released), enables kept in registers",
                "strictval_big13_benny": "started before the last rule fix (worker r3-065 at 90915c2)"}
CAUSE = {
    **{d: ("2026-12-04", "first batch (r3-027): a class code next to the LAB grid's hole; fixed by the hole rule "
           "(class codes don't apply next to X1-X9 / Y15-Y19)") for d in
       ("rd6000", "rd6022", "rd6030", "rd6031", "rd6037", "rd6045")},
    **{d: ("2026-12-04", "same batch, recorded with the six above; same region, not rechecked separately")
       for d in ("rd6066", "rd6070", "rd6079")},
    "rd5591": ("2026-12-04", "r4r4 rule beside the clock spine lacked a cell; fixed: no r4r4 rule there"),
    "rd12003": ("2026-12-05", "the C4_X5_Y9_I22 tap episode: 4 of 4 valid rechecks were the cross-check's RCF (the D5 "
                "branch listed a shared C4 twice), not the bitstream; this one couldn't be rechecked validly"),
    **{d: ("2026-12-06", "the C4_X5_Y9_I22 tap episode: rechecked with the fixed RCF writer, bit-identical (an "
           "artifact of the cross-check, not the bitstream)") for d in ("rd14075", "rd14337", "rd14398", "rd16365")},
    **{d: ("2026-12-06", "the C4_X5_Y9_I22 tap episode; couldn't be rechecked validly (netlist rebuilt with another "
           "Yosys version)") for d in ("rd14348", "rd14660", "rd14811")},
    "rd17007": ("2026-12-08", "r4r4 key I11 -> I10 (+4) with Quartus corrections elsewhere; fixed: contradicted keys "
                "aren't rules, consistent corrections applied"),
    "rd30051": ("2026-12-07", "LE configuration across a plane boundary; fixed: lutpos.le_base"),
    "rd30123": ("2026-12-07", "same signature as rd30051 (all branches honoured, 11 core bits); not rechecked"),
    "rd38148": ("2026-12-08", "r4r4 key I11 -> I10 (+4), as rd17007; same fix"),
    "rd45093": ("2026-12-09", "a LUT input tied to a constant: Quartus encodes it differently (4 LUT-mask cells); "
                "fixed: such designs are refused"),
}


def main() -> int:
    tracked = set(subprocess.run(["git", "ls-files", "out/strictval_*.json", "out/strictval_*.json.gz"], cwd=HERE, capture_output=True,
                                 text=True).stdout.split())
    rech = json.load(open(os.path.join(OUT, "xcheck_rechecks.json")))
    # finish times: a committed manifest (file times don't survive a clone); entries added from the file time once
    # (worker batches: when their results were copied here, shortly after they finished)
    mp = os.path.join(OUT, "validation_manifest.json")
    man = json.load(open(mp)) if os.path.exists(mp) else {}
    # big batches are committed gzipped (retro 2026-12-18); a batch is read from its tracked file, plain or .gz
    path = {}
    for t in tracked:
        n = os.path.basename(t).split(".json")[0]
        if n in path:
            raise SystemExit(f"{n}: tracked both plain and gzipped")
        path[n] = os.path.join(HERE, t)
    for f in glob.glob(os.path.join(OUT, "strictval_*.json")) + glob.glob(os.path.join(OUT, "strictval_*.json.gz")):
        n = os.path.basename(f).split(".json")[0]
        if path.get(n) == f and n not in man:
            man[n] = datetime.datetime.fromtimestamp(os.path.getmtime(f)).strftime("%Y-%m-%d %H:%M")
    json.dump(dict(sorted(man.items(), key=lambda t: t[1])), open(mp, "w"), indent=1)
    rows, head = [], dict(batches=0, designs=0, cert=0, ident=0, rechecked=0, unver=0, false=0)
    for name in sorted(man, key=lambda n: man[n]):
        f = path.get(name)
        if not f or not os.path.exists(f):
            continue
        r = json.load(gzip.open(f, "rt") if f.endswith(".gz") else open(f))
        cert = [k for k, v in r.items() if v.get("certified")]
        ident = [k for k in cert if r[k].get("identical")]
        unver = [k for k in cert if r[k].get("unverified")]
        rc = [k for k in unver if k in rech and "RCF-mode bit" in rech[k]["core_differing"]]
        false = [k for k in cert if r[k].get("false_certificate")]
        # issue #38: "false" only because Quartus promoted an async clear to a global, overriding the forced routing;
        # re-checked with AUTO_GLOBAL_REGISTER_CONTROLS OFF, bit-identical: counted as re-checked, listed below
        fixed = [k for k in false if k in rech and rech[k].get("batch") == name and "issue #38" in rech[k].get("rechecked", "")
                 and "RCF-mode bit" in rech[k]["core_differing"]]
        false = [k for k in false if k not in fixed]
        when = datetime.datetime.strptime(man[name], "%Y-%m-%d %H:%M")
        # the working tree each record was made on (issue #6: strictval records "dirty", the tracked files that
        # differed from the commit; older records don't have the field)
        dirty = [k for k, v in r.items() if v.get("dirty")]
        tree = ("not recorded" if not any("dirty" in v for v in r.values())
                else f"{len(dirty)} on a dirty tree" if dirty else "clean")
        rows.append((name, when, len(r), len(cert), len(ident), len(rc) + len(fixed), len(unver) - len(rc), false, tree))
        # goal-D batches (C10LP_GOALD=1: solved codes accepted) are goal D's record, not goal C's headline
        if when > LAST_FIX and name not in OTHER_TABLES and "goald" not in name:
            for k, n in zip(head, (1, len(r), len(cert), len(ident), len(rc) + len(fixed), len(unver) - len(rc), len(false))):
                head[k] += n
    c3 = json.load(open(os.path.join(OUT, "c3set_r73.json")))
    L = ["# Validation results", "",
         "Generated by `mapping/valsummary.py` from the committed result files (`out/strictval_*.json[.gz]`, "
         "`out/xcheck_rechecks.json`, `out/c3set_r73.json`). Each certified design's file was compared afterwards "
         "with Quartus's build of the same placement and routing: \"identical\" means every routing branch honoured and "
         "no core bit differing but Quartus's RCF-mode bit (47, 197, 4), periphery identical.", "",
         f"**Since the last fix to the certification rules ({LAST_FIX:%Y-%m-%d %H:%M}), on the released tables:** "
         f"{head['batches']} batches, {head['designs']} fresh designs, {head['cert']} certified; {head['ident']} "
         f"bit-identical at the first cross-check and {head['rechecked']} more on a recheck (10: the cross-check hadn't run, "
         f"an over-long file name; 36 of `strictval_gen2_benny`, issue #38: Quartus had promoted each design's async "
         f"clear to a global network, overriding the forced routing, so the first cross-check differed; re-checked on "
         f"the same files with AUTO_GLOBAL_REGISTER_CONTROLS OFF, every branch honoured and bit-identical); "
         f"{head['unver']} unverified; **{head['false']} false**.", "",
         "What this does and doesn't show (external review, PR #1): the designs come from one generator "
         "(`mapping/designcheck.py`) and were placed in one area (X4-X9, Y8-Y14), the same distribution the area and "
         "the flow were tuned on; with 0 false in this many, the false-certificate rate on that distribution is below "
         "about 3 / N per design (the rule of three).", "",
         f"Composition set (C3, `out/c3set_r73.json`): {sum(1 for v in c3.values() if v.get('certified'))} / "
         f"{len(c3)} certified, {sum(1 for v in c3.values() if v.get('identical'))} bit-identical; two of them (c3_chain1, c3_chain2) "
         "were wrong all the same, see the end of this page.", "",
         "## Every batch", "",
         "| Batch | Finished | Designs | Certified | Identical | Rechecked identical | Unverified | False | Tree |",
         "|---|---|---|---|---|---|---|---|---|"]
    for name, when, n, c, i, rc, u, fl, tree in rows:
        note = f" ({OTHER_TABLES[name]})" if name in OTHER_TABLES else ""
        L.append(f"| `{name}`{note} | {when:%Y-%m-%d %H:%M} | {n} | {c} | {i} | {rc} | {u} | {len(fl)} | {tree} |")
    L += ["", "## Every false certificate, with its cause and fix", "",
          "| Design | Batch | Fixed | Cause (RESEARCH_LOG.md) |", "|---|---|---|---|"]
    for name, _w, *_x, fl, _tree in rows:
        for d in fl:
            day, why = CAUSE.get(d, ("?", "not recorded"))
            L.append(f"| {d} | `{name}` | {day} | {why} |")
    # identical to Quartus's build, so no batch counts them: found from the source's side (#108)
    for d in ("c3_chain1", "c3_chain2"):
        L.append(f"| {d} | `c3set_r73` | 2026-12-31 | **bit-identical to Quartus, and wrong:** the source starts a register at 1, the device "
                 "starts them all at 0; the value was dropped before our netlist, which is what Quartus gets too (#108). Such registers are "
                 "refused now; the two designs, changed to start at 0, certify and are identical |")
    open(os.path.join(HERE, "docs", "VALIDATION.md"), "w").write("\n".join(L) + "\n")
    print(f"docs/VALIDATION.md: {len(rows)} batches; headline {head}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
