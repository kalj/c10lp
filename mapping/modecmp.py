#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Goal E, criterion E2 (#85): standard mode against strict mode on the same designs, as a user runs them.

For each seed, the design mapping/strictval.py would generate (designcheck; SV_MAXREG / SV_GEN / SV_ENA as there) is
built twice with goal D's defaults and the full checks: `make design V TOP` (standard) and `make design V TOP
STRICT=1` (strict). Both end with design.py's verdict line ("all checks PASS" or not), so success means the same in
both modes: a file the flow says is safe to load. Per mode: success, the failing step, wall time.

  modecmp.py N SEED0 [--jobs J] [--name NAME]   -> out/modecmp_NAME.json (one record per design) and a summary

Not a validation record (no "certified" field; the out/strictval_* summaries and the existence data never read it).
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping")]
OUT = os.path.join(HERE, "out")
TIMEOUT = int(os.environ.get("MC_TIMEOUT", "1800"))      # per build, s


def source(seed: int) -> str:
    import designcheck as DC
    mx = int(os.environ.get("SV_MAXREG", "8"))
    if os.environ.get("SV_GEN") == "3":
        return DC.design3(seed)
    if os.environ.get("SV_GEN") == "2":
        return DC.design2(seed, mx)
    return DC.design(seed, mx, os.environ.get("SV_ENA") == "1")


def build(top: str, v: str, strict: bool) -> dict:
    import signal
    t0 = time.time()
    # (#93: plain `make design` is the strict flow now; the old standard mode is the developer flow, DEV_UNCERTIFIED=1)
    p = subprocess.Popen(["make", "design", f"V={v}", f"TOP={top}"] + ([] if strict else ["DEV_UNCERTIFIED=1"]), cwd=HERE,
                         env=dict(os.environ, C10LP_GOALD="1"), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                         text=True, start_new_session=True)
    try:
        txt = p.communicate(timeout=TIMEOUT)[0]
    except subprocess.TimeoutExpired:
        os.killpg(p.pid, signal.SIGKILL)
        p.communicate()
        txt = "FAILED: timeout"
    ok = "all checks PASS" in txt
    why = None
    if not ok:
        why = next((ln for ln in reversed(txt.splitlines())
                    if ln.startswith(("FAILED", "STRICT: REFUSED", "STRICT:", "->", "gate:"))), txt.strip()[-200:])
    # the step lines, so a failure says which check failed (the verdict line alone doesn't)
    steps = [ln[:200] for ln in txt.splitlines() if ln.startswith((
        "FAILED", "STRICT:", "decode:", "decompile:", "timing:", "core bits differing", "branches honoured", "gate:",
        "WARNING:", "Quartus", "ycheck"))]
    return {"ok": ok, "seconds": round(time.time() - t0), "why": (why or "")[:300], "steps": steps[-12:]}


def one(seed: int) -> tuple:
    top = f"mc{seed}"
    v = os.path.join(OUT, f"{top}.v")
    src = source(seed)
    open(v, "w").write(re.sub(r"\bmodule\s+rd\d+\b", f"module {top}", src) if f"module {top}" not in src else src)
    rec = {"registers": len(re.findall(r"always @", src))}
    rec["standard"] = build(top, v, False)
    rec["strict"] = build(top, v, True)
    return top, rec


def main() -> int:
    a = sys.argv[1:]
    n, seed0 = int(a[0]), int(a[1])
    jobs = int(a[a.index("--jobs") + 1]) if "--jobs" in a else 4
    name = a[a.index("--name") + 1] if "--name" in a else "default"
    path = os.path.join(OUT, f"modecmp_{name}.json")
    res = json.load(open(path)) if os.path.exists(path) else {}
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=HERE, capture_output=True, text=True).stdout.strip()
    todo = [s for s in range(seed0, seed0 + n) if f"mc{s}" not in res]
    with ThreadPoolExecutor(jobs) as ex:
        for f in as_completed([ex.submit(one, s) for s in todo]):
            top, rec = f.result()
            rec["commit"] = commit
            res[top] = rec
            json.dump(res, open(path, "w"), indent=1)
            print(f"{top} ({rec['registers']} reg): standard {'PASS' if rec['standard']['ok'] else 'fail'} "
                  f"{rec['standard']['seconds']} s, strict {'PASS' if rec['strict']['ok'] else 'fail'} "
                  f"{rec['strict']['seconds']} s", flush=True)
    st = [r["standard"] for r in res.values()]
    sc = [r["strict"] for r in res.values()]
    med = lambda xs: sorted(xs)[len(xs) // 2] if xs else None
    print(f"{len(res)} designs: standard {sum(r['ok'] for r in st)} pass (median {med([r['seconds'] for r in st])} s), "
          f"strict {sum(r['ok'] for r in sc)} pass (median {med([r['seconds'] for r in sc])} s); "
          f"strict-only {sum(1 for r in res.values() if r['strict']['ok'] and not r['standard']['ok'])}, "
          f"standard-only {sum(1 for r in res.values() if r['standard']['ok'] and not r['strict']['ok'])} -> {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
