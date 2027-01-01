#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Merge the machines' accepted solved tables (mapping/holdout.py on each) into out/measured_classsolve_accepted.json.

A key enters if any machine accepted it, unless two machines accepted different codes (then neither); each entry
records `accepted_by` and `sources`, the data sources behind those tables (SOURCE: the coordinator solves from
Quartus's own corpus only, C10LP_SOLVE_SOURCE=corpus; the worker from its fuzz builds).  A key accepted from two data
sources has had two independent tests (different kinds of specimens; the user's decision, 2026-12-13: the source counts,
not the machine); a key from one source is provisional.
  mergesolved.py NAME=FILE [NAME=FILE ...] [--out NAME]   e.g. coordinator=out/classsolve_accepted_coordinator.json
  mergesolved.py --release [--check]      the released table, from RELEASE's inputs; --check: compare with the files in out/, write nothing (#117)
"""
import collections
import json
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))



# the data source behind each machine's table (the coordinator: C10LP_SOLVE_SOURCE=corpus)
SOURCE = {"coordinator": "Quartus corpus", "worker": "fuzz", "worker_b": "fuzz"}

# The released table's inputs (#117: they were recorded nowhere, and a merge without the last four lists gave 27 keys too many).  A new input or
# list goes here, and tests/test_merge_release.py checks that they still give out/measured_classsolve_accepted.json, byte for byte.
RELEASE = ("coordinator=out/classsolve_accepted_coordinator.json worker=out/classsolve_accepted_worker.json "
           "--solved coordinator=out/measured_classsolve.json --solved worker=out/classsolve_worker.json --reject out/reject_manual.json "
           "--reject out/wwcheck_report_prev.json --reject out/holdout_report_worker.json --reject out/holdout_report_coordinator.json "
           "--reject out/tiersample106.json").split()


def store(obj, path: str, check: bool, **fmt) -> bool:
    """Write obj as JSON, or (check) say whether the file already is exactly that."""
    text = json.dumps(obj, **fmt)
    if check:
        same = open(path).read() == text
        print(f"{os.path.relpath(path, HERE)}: {'the same, byte for byte' if same else 'DIFFERENT'}")
        return same
    open(path, "w").write(text)
    return True


def main() -> int:
    tabs, reject, solved = {}, {}, {}
    args = sys.argv[1:]
    check = "--check" in args
    args = [a for a in args if a != "--check"]
    if "--release" in args:
        if len(args) > 1:
            raise SystemExit("mergesolved: --release takes its inputs from RELEASE, no others")
        args = list(RELEASE)
    out_name = "measured_classsolve_accepted.json"         # --out NAME: another table in out/ (the row-pooled keys,
    if "--out" in args:                                     # measured_classsolve_accepted_pooled.json, 2026-12-14)
        i = args.index("--out")
        out_name = args[i + 1]
        del args[i:i + 2]
    while "--solved" in args:                            # NAME=FILE: a machine's solved table (accepted or not), issue #32:
        i = args.index("--solved")                       # a key another machine solved differently is a disagreement
        n_, f_ = args[i + 1].split("=", 1)               # even if that machine didn't accept it
        solved[n_] = json.load(open(os.path.join(HERE, f_)))
        del args[i:i + 2]
    while "--reject" in args:                            # a mapping/wwcheck.py report: keys contradicted on Quartus's
        i = args.index("--reject")                       # own bitstreams are out (contradicted nowhere)
        r_ = json.load(open(os.path.join(HERE, args[i + 1])))
        # a wwcheck report ("fails") or a holdout report ("eval_failures": once the rate is taken, a key seen failing on
        # Quartus-routed data leaves the table; the quoted rate, measured before removal, is conservative for the rest)
        reject |= r_.get("fails", {}) | r_.get("eval_failures", {})
        # a mapping/tiersample.py result: keys measured wrong or doubtful directly (issue #27: r3-106's one 'possible
        # extra cell' stays out until followed up)
        reject |= {k: e for k, e in r_.items() if isinstance(e, dict)
                   and str(e.get("verdict", "")).startswith(("code cell not set", "possible extra cell"))}
        del args[i:i + 2]
    for a in args:
        name, f = a.split("=", 1)
        tabs[name] = json.load(open(os.path.join(HERE, f)))
    keys = set().union(*tabs.values())
    merged, dropped, rejected = {}, 0, 0
    for k in sorted(keys):
        if k in reject:
            rejected += 1
            continue
        by = {n: t[k] for n, t in tabs.items() if k in t}
        codes = {json.dumps(sorted(map(tuple, e["code"]))) for e in by.values()}
        if len(codes) > 1:
            dropped += 1
            continue
        e = dict(next(iter(by.values())))
        e["accepted_by"] = sorted(by)
        e["sources"] = sorted({SOURCE.get(n_, n_) for n_ in by})
        e["heldout_uses_by"] = {n: by[n].get("heldout_uses") for n in sorted(by)}
        merged[k] = e
    # no two inputs of one mux (same v kind / index / class) may have the same code: one of them is wrong, and until it
    # is known which, both are out (external review, PR #1: C4 0 and C4 18 into local line 9); a code that is a subset
    # of another input's is reported (the larger may have absorbed a cell, or the smaller lacks one)
    # (over every candidate key of every table, rejected ones included: a rejected key's code still contradicts an
    # accepted one with the same cells)
    fam = collections.defaultdict(dict)
    for t in tabs.values():
        for k, e in t.items():
            f = k.split("|")
            fam[(f[4], f[5], f[6])].setdefault(k, frozenset(map(tuple, e["code"])))
    fam = {fk: list(d.items()) for fk, d in fam.items()}
    same, subset = set(), []
    for ks in fam.values():
        for i, (k1, c1) in enumerate(ks):
            for k2, c2 in ks[i + 1:]:
                if c1 == c2:
                    same |= {k1, k2}
                elif c1 < c2 or c2 < c1:
                    subset.append((k1, k2))
    for k in same:
        merged.pop(k, None)
    # issue #32: a merged key whose code differs from another machine's solve (accepted there or not) is held out: two
    # sources disagree and it isn't known which is right
    norm = lambda c: json.dumps(sorted(map(tuple, c)))
    solve_conflict = {}
    for k in list(merged):
        mine = norm(merged[k]["code"])
        other = {n_: t_[k]["code"] for n_, t_ in solved.items() if k in t_ and n_ not in merged[k]["accepted_by"]
                 and norm(t_[k]["code"]) != mine}
        if other:
            solve_conflict[k] = {"merged code": merged[k]["code"], "accepted_by": merged[k]["accepted_by"], "other solves": other}
            del merged[k]
    good = store({"equal codes (both out)": sorted(same), "subset codes (reported)": subset,
               "another machine solved a different code (held out, issue #32)": solve_conflict},
                 os.path.join(HERE, "out", "mergesolved_conflicts.json" if out_name == "measured_classsolve_accepted.json"
                              else out_name.replace(".json", "_conflicts.json")), check, indent=0)
    good &= store(merged, os.path.join(HERE, "out", out_name), check, separators=(",", ":"))
    two = sum(1 for e in merged.values() if len(e["sources"]) >= 2)
    print(f"merged {len(merged)} keys: {two} accepted from two data sources (Quartus corpus + fuzz), {len(merged) - two} from one (provisional); "
          f"{dropped} dropped (the machines' codes differ), {rejected} rejected (failed the whole-window check or an evaluation half), "
          f"{len(same)} out (equal codes into one mux), {len(solve_conflict)} held out (another machine solved a different code), "
          f"{len(subset)} subset pairs reported (out/mergesolved_conflicts.json)")
    return 0 if good else 1


if __name__ == "__main__":
    sys.exit(main())
