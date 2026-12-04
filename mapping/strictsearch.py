#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Goal C (R4): search placement regions for a design that routes in the strict database and certifies.

Candidate regions: pairs of adjacent LABs (and 2 x 2 blocks) that every input pin of the Vidor test set reaches and
D5 is driven from (pin path library, out/iopaths.json), nearest the die centre first.  Each is tried with
`make design STRICT=1 NOCHECK=1` (C10LP_REGIONS); the first that routes is certified (certify.py --strict).
Results appended to out/strictsearch_<top>.json.

  strictsearch.py V TOP [--max N] [--blocks | --scored] [--part K/N]   (--scored: out/regionscore.json's order)   (--part: every N-th candidate from K, for parallel runs)
"""
import json
import os
import re
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(HERE, "out")


def candidates(blocks: bool) -> list:
    d = json.load(open(os.path.join(OUT, "iopaths.json")))
    reach = {}
    for key in d["input"]:
        pin, line = key.split("|")
        m = re.match(r"LOCAL_INTERCONNECT_X(\d+)_Y(\d+)_N0_I\d+$", line)
        reach.setdefault(pin, set()).add((int(m[1]), int(m[2])))
    outl = {tuple(map(int, re.match(r"LE_BUFFER_X(\d+)_Y(\d+)", b).groups())) for b in d["output"]}
    labs = set().union(*reach.values()) | outl
    out = []
    for a in sorted(labs):
        shapes = [[(a[0] + 1, a[1])], [(a[0], a[1] + 1)]]
        if blocks:
            shapes.append([(a[0] + 1, a[1]), (a[0], a[1] + 1), (a[0] + 1, a[1] + 1)])
        for rest in shapes:
            grp = [a] + rest
            if not all(g in labs for g in grp):
                continue
            if all(any(g in reach[p] for g in grp) for p in reach) and any(g in outl for g in grp):
                xs, ys = [g[0] for g in grp], [g[1] for g in grp]
                out.append(f"{min(xs)},{min(ys)},{max(xs)},{max(ys)}")
    return sorted(set(out), key=lambda r: abs(sum(map(int, r.split(",")[::2])) / 2 - 20) +
                  abs(sum(map(int, r.split(",")[1::2])) / 2 - 14))


def main() -> int:
    a = sys.argv[1:]
    v, top = a[0], a[1]
    mx = int(a[a.index("--max") + 1]) if "--max" in a else 200
    if "--scored" in a:                                  # the regions ranked by mapping/regionscore.py, best first
        regs = [r["box"] for r in json.load(open(os.path.join(OUT, "regionscore.json")))][:mx]
    else:
        regs = candidates("--blocks" in a)[:mx]
    part = ""
    if "--part" in a:
        k, n = map(int, a[a.index("--part") + 1].split("/"))
        regs, part = regs[k::n], f"_{k}of{n}"
    logp = os.path.join(OUT, f"strictsearch_{top}{part}.json")
    log = json.load(open(logp)) if os.path.exists(logp) else {}
    print(f"{len(regs)} candidate regions for {top}", flush=True)
    for r in regs:
        if r in log:
            continue
        t0 = time.time()
        env = dict(os.environ, C10LP_REGIONS=r)
        try:
            p = subprocess.run(["make", "design", f"V={v}", f"TOP={top}", "STRICT=1", "NOCHECK=1"], cwd=HERE, env=env,
                               capture_output=True, text=True, timeout=2400)
            txt = p.stdout + p.stderr
        except subprocess.TimeoutExpired:
            txt = "FAILED: timeout (2400 s)"
        ok = "FAILED" not in txt
        last = [l for l in txt.splitlines() if re.search(r"round|FAILED|hops|certif", l)][-1:]
        log[r] = {"routed": ok, "s": round(time.time() - t0), "last": (last[0] if last else "")[:200]}
        if ok:
            c = subprocess.run([sys.executable, "flow/certify.py", "--strict", top], cwd=HERE, capture_output=True,
                               text=True)
            log[r]["certify"] = c.stdout.strip().splitlines()[:1] + c.stdout.strip().splitlines()[-1:]
        json.dump(log, open(logp, "w"), indent=1)
        print(f"{r}: {'ROUTED ' + str(log[r].get('certify')) if ok else 'no'} ({log[r]['s']} s) {log[r]['last'][:90]}",
              flush=True)
        if ok and "certified" in " ".join(log[r].get("certify", [])).lower() and "not" not in " ".join(log[r]["certify"]).lower():
            print("FIRST STRICTLY CERTIFIED PLACEMENT:", r, flush=True)
            return 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
