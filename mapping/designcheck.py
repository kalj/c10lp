#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Stress test of the open flow on random designs: how general are the models? (option B, design-driven gaps)

Each design: NREG registers on the 48 MHz clock K, r_i <= a random 3-4 input function of D1..D4 (A..D) and other
registers, Q = r_0; some registers get a clock enable from a pin.  Yosys -> c10lp_netlist --io -> nextpnr
(npnr_io.py) -> npnr2asm -> flow/ycheck.py (Quartus with our placement and routing forced).  Per design: routed or
not, RCF errors, branches honoured, core cells differing (besides the RCF-mode bit).  No board runs.
Output: out/designcheck.json {name: {...}} and a summary line.

  designcheck.py [N] [SEED0] [MAXREG] [--jobs J]   (MAXREG > 8: 10..MAXREG registers; J designs in parallel, default
                                                  3 or DC_JOBS)
  designcheck.py --verilog FILE TOP [...]      (existing designs, e.g. examples/lock.v lock)
"""
from __future__ import annotations

import json
import os
import random
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # the repo root
OUT = os.path.join(HERE, "out")
RES = os.environ.get("DC_RES", os.path.join(OUT, "designcheck.json"))   # DC_RES: a separate results file
OPS = ["&", "|", "^"]


def design(seed: int, maxreg: int = 8, ena: bool = False) -> str:
    """ena (issue #4): every design gets a clock enable from a pin (otherwise half do); without it a seed's design is
    as before."""
    rnd = random.Random(seed)
    nreg = rnd.randint(3, 8) if maxreg <= 8 else rnd.randint(10, maxreg)
    sig = ["A", "B", "C", "D"] + [f"r[{i}]" for i in range(nreg)]
    lines = [f"// random design {seed} (mapping/designcheck.py)",
             f"module rd{seed}(input wire K, input wire A, input wire B, input wire C, input wire D, output wire Q);",
             f"  reg [{nreg - 1}:0] r = 0;"]
    en = rnd.choice(["A", "B"] if ena else ["A", "B", None, None])
    for i in range(nreg):
        terms = rnd.sample(sig, rnd.randint(2, 4))
        expr = terms[0]
        for t in terms[1:]:
            expr = f"({expr} {rnd.choice(OPS)} {'~' if rnd.random() < 0.3 else ''}{t})"
        cond = f"if ({en}) " if en and i % 2 else ""
        lines.append(f"  always @(posedge K) {cond}r[{i}] <= {expr};")
    lines += ["  assign Q = r[0];", "endmodule"]
    return "\n".join(lines) + "\n"



def design3(seed: int) -> str:
    """Issue #47's pattern on purpose (Kepler: a batch made to contain it before strict mode stops refusing it): a wire
    w that one register stores (so the LUT and that register share an LE) and that also leaves the LE, to another
    register's logic (a local line or an LE buffer, wherever placement puts the reader) or straight to Q; that
    register itself used by other logic or not.  Whether the packed netlist really has the pattern is counted after
    synthesis (strictval's records + ynet), not assumed."""
    rnd = random.Random(seed ^ 0x47)
    nreg = rnd.randint(3, 6)
    pins = ["A", "B", "C", "D"]
    regs = [f"r[{i}]" for i in range(nreg)]
    k = rnd.randrange(nreg)                                # r[k] <= w: the LE holding w's LUT and r[k]
    # w leaves to Q: in this flow the other form (w read by another register's logic) never keeps the pattern after
    # packing (ynet gives the register its own LE when its LUT also feeds other logic; 0 of 100 in the first batch)
    to_q = True
    k_used = rnd.random() < 0.5                            # r[k] read by other logic, or only kept alive by Q
    others = [r for r in regs if r != regs[k]]
    w_terms = rnd.sample(pins, 2) + rnd.sample(others, min(2, len(others)))
    lines = [f"// random design {seed}, generator 3 (mapping/designcheck.py design3: issue #47's pattern)",
             f"module rd{seed}(input wire K, input wire A, input wire B, input wire C, input wire D, output wire Q);",
             f"  reg [{nreg - 1}:0] r = 0;",
             f"  (* keep *) wire w = ({' ^ '.join(w_terms[:2])}) {rnd.choice(['&', '|', '^'])} ({' ^ '.join(w_terms[2:]) or 'A'});",
             f"  always @(posedge K) {regs[k]} <= w;"]
    for i, r in enumerate(regs):
        if i == k:
            continue
        pool = [x for x in regs if x != r and (k_used or x != regs[k])] + pins
        terms = rnd.sample(pool, min(3, len(pool)))
        if not to_q and i == (k + 1) % nreg:
            terms = ["w"] + [t for t in terms if t != "w"][:2]  # w read by another register's logic
        if k_used and i == (k + 2) % nreg and regs[k] not in terms:
            terms = [regs[k]] + terms[:2]                   # r[k] read by other logic (else synthesis drops it)
        lines.append(f"  always @(posedge K) {r} <= {' ^ '.join(terms)};")
    # (the first batch: synthesis folded w into its readers' LUTs and no design kept the pattern; w is kept now, and in
    # the "to Q" form Q is w itself, as in examples/combout_issue47.v)
    if to_q:
        lines.append("  assign Q = w;")
    else:
        q = ([regs[k]] if not k_used else []) + rnd.sample(others, min(2, len(others)))
        lines.append(f"  assign Q = {' ^ '.join(q)};")
    lines.append("endmodule")
    return "\n".join(lines) + "\n"


def design2(seed: int, maxreg: int = 8) -> str:
    """The broader generator (issue #3): besides design()'s single-level functions,
      - multi-level logic: shared intermediate wires (functions of pins, registers and earlier wires), each used by
        several registers;
      - higher fan-out: a few "hub" registers drawn far more often than the rest;
      - clears: an asynchronous clear from a pin, or a synchronous clear (if (pin) r <= 0), on some registers;
      - clock enables as design() (a pin, on some registers);
      - more observable registers: Q is the parity of up to 8 registers, not r[0] alone.
    The plugin's LAB rules (one enable / sync-clear net per LAB, not both) stay the placer's to meet."""
    rnd = random.Random(seed ^ 0x5EED2)
    nreg = rnd.randint(3, 8) if maxreg <= 8 else rnd.randint(10, maxreg)
    pins = ["A", "B", "C", "D"]
    regs = [f"r[{i}]" for i in range(nreg)]
    hubs = rnd.sample(regs, min(2, nreg))
    ctl = rnd.choice(["aclr", "sclr", "en", "en+aclr", None])
    cpin = rnd.choice(pins)
    lines = [f"// random design {seed}, generator 2 (mapping/designcheck.py design2)",
             f"module rd{seed}(input wire K, input wire A, input wire B, input wire C, input wire D, output wire Q);",
             f"  reg [{nreg - 1}:0] r = 0;"]

    def pick(pool):
        return rnd.choice(hubs) if hubs and rnd.random() < 0.4 else rnd.choice(pool)

    def fn(pool, k, need=None):
        terms = [need] if need else []
        while len(terms) < min(k, len(set(pool))):        # distinct terms (a repeated one folds away)
            t = pick(pool)
            if t not in terms:
                terms.append(t)
        rnd.shuffle(terms)
        expr = terms[0]
        for t in terms[1:]:
            expr = f"({expr} {rnd.choice(OPS)} {'~' if rnd.random() < 0.3 else ''}{t})"
        return expr
    wires = []
    for j in range(rnd.randint(1, max(2, nreg // 2))):
        e = fn(pins + regs + wires, rnd.randint(2, 4))
        lines.append(f"  wire w{j} = {e};")
        wires.append(f"w{j}")
    data_pins = [p_ for p_ in pins if p_ != cpin] if ctl else pins
    for i in range(nreg):
        # most registers read a shared wire (multi-level logic, each wire with several readers)
        e = fn(data_pins + regs + wires, rnd.randint(2, 4), rnd.choice(wires) if rnd.random() < 0.7 else None)
        on = ctl and i % 2 == 1
        if on and "aclr" in ctl:
            en = f"if ({rnd.choice([p_ for p_ in pins if p_ != cpin])}) " if ctl == "en+aclr" else ""
            lines.append(f"  always @(posedge K or posedge {cpin}) if ({cpin}) r[{i}] <= 0; else {en}r[{i}] <= {e};")
        elif on and ctl == "sclr":
            lines.append(f"  always @(posedge K) if ({cpin}) r[{i}] <= 0; else r[{i}] <= {e};")
        elif on and ctl == "en":
            lines.append(f"  always @(posedge K) if ({cpin}) r[{i}] <= {e};")
        else:
            lines.append(f"  always @(posedge K) r[{i}] <= {e};")
    obs = rnd.sample(regs, min(nreg, rnd.randint(2, 8)))
    lines += [f"  assign Q = {' ^ '.join(obs)};", "endmodule"]
    return "\n".join(lines) + "\n"

def cell_fixes(top: str, e: dict) -> dict:
    """Corrections a cross-check proves (all branches honoured): each extra cell of ours that exactly one hop of our
    routes claims.  With no unexplained Quartus cell, that hop's entry drops the cell; else the hop is marked refused
    (its pricing is wrong and the right one unknown)."""
    import ast
    sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping")]
    import lutpos
    import rcfforce as F
    import routegraph as G
    import switchmodel as S
    det = e.get("detail", "")
    mo, mq = re.search(r"ours 1: (\[.*?\])", det), re.search(r"Quartus 1: (\[.*?\])", det)
    if not mo or not mq:
        return {}
    ours = {tuple(c) for c in ast.literal_eval(mo[1])} - {(47, 197, 4)}
    qs = {tuple(c) for c in ast.literal_eval(mq[1])}
    m = S.Model()
    norm = lambda c: G.cell_of(c[0], c[1] + lutpos.PLANE_START[c[2]]) or tuple(c)
    claims = {}
    for _sig, bl in F.branches(open(os.path.join(OUT, f"ypnr_{top}.rcf")).read()).items():
        for path, _d in bl:
            for u, v in zip(path, path[1:]):
                b = [norm(c) for c in (m.bits(u, v) or [])]
                if set(b) & ours:
                    claims[(u, v)] = b
    out = {}
    # a Quartus-only cell next to a hop's single-cell entry (frame +-2, row +-1): that entry's missing partner (rd208:
    # a C4 tap (247,78,5) without (245,79,5))
    row = lambda c: c[1] + lutpos.PLANE_START[c[2]]
    singles = {}
    for _sig, bl in F.branches(open(os.path.join(OUT, f"ypnr_{top}.rcf")).read()).items():
        for path, _d in bl:
            for u, v in zip(path, path[1:]):
                b = [norm(c) for c in (m.bits(u, v) or [])]
                if len(b) == 1:
                    singles[(u, v)] = b
    for q in qs:
        near = [h for h, b in singles.items() if abs(b[0][0] - q[0]) <= 2 and abs(row(b[0]) - row(q)) <= 1]
        if len(near) == 1:
            u, v = near[0]
            out[f"{u}->{v}"] = {"cells": [list(singles[near[0]][0]), list(q)], "added": [list(q)],
                                "evidence": f"{top} cross-check: all honoured, the partner Quartus sets"}
    # a hop onto an R24 whose start LAB has the Quartus-only cell at (-20, -29): that R24 driver's enable, which the
    # long-wire learner drops as too common (set for 55% of hops onto R24, mostly from the west; mul design: 3 of 8)
    if qs and not ours:
        import longwire as LW
        for _sig, bl in F.branches(open(os.path.join(OUT, f"ypnr_{top}.rcf")).read()).items():
            for path, _d in bl:
                for u, v in zip(path, path[1:]):
                    pv = S.parse(v)
                    if not pv or pv[0] != "R24":
                        continue
                    an = LW.anchor(pv[1], pv[2])
                    c = G.cell_of(an[0] - 20, an[1] - 29) if an else None
                    if c in qs and f"{u}->{v}" not in out:
                        b = [norm(x) for x in (m.bits(u, v) or [])]
                        out[f"{u}->{v}"] = {"cells": [list(x) for x in b] + [list(c)], "added": [list(c)],
                                            "evidence": f"{top} cross-check: all honoured, the R24 enable Quartus sets"}
    # one Quartus-only cell in the frame band of exactly one multi-cell hop of our routes, in the same LAB (within 69
    # rows): that hop's third cell (rd935 / rd941: R4_X11_Y13 I31 -> C4_X10_Y9 I22, pair plus (421, 119, 4))
    if len(qs) == 1 and not ours and not out:
        q = next(iter(qs))
        allh = {}
        for _sig, bl in F.branches(open(os.path.join(OUT, f"ypnr_{top}.rcf")).read()).items():
            for path, _d in bl:
                for u, v in zip(path, path[1:]):
                    b = [norm(c) for c in (m.bits(u, v) or [])]
                    if len(b) >= 2:
                        allh[(u, v)] = b
        band = [h for h, b in allh.items() if min(c[0] for c in b) - 1 <= q[0] <= max(c[0] for c in b) + 1
                and all(abs(row(c) - row(q)) <= 69 for c in b)]
        if len(band) == 1:
            u, v = band[0]
            out[f"{u}->{v}"] = {"cells": [list(c) for c in allh[band[0]]] + [list(q)], "added": [list(q)],
                                "evidence": f"{top} cross-check: all honoured, a third cell Quartus sets"}
    for c in ours:
        hops = [h for h, b in claims.items() if c in b]
        if len(hops) != 1:
            continue
        (u, v), b = hops[0], claims[hops[0]]
        keep = [list(x) for x in b if x not in ours]
        out[f"{u}->{v}"] = ({"cells": keep, "dropped": [list(c)], "evidence": f"{top} cross-check: all honoured"}
                            if keep and not qs else {"refused": True, "evidence": f"{top} cross-check: wrong cells"})
    return out


def run(cmd, timeout=1800, env=None):
    # own process group, killed whole on a timeout: npnr_io.py's nextpnr children were left running (10 orphans)
    p = subprocess.Popen(cmd, cwd=HERE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                         start_new_session=True, env=env)
    try:
        out, _ = p.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        import signal
        os.killpg(p.pid, signal.SIGKILL)
        p.communicate()
        return 124, f"timeout after {timeout} s"           # a design that can't be routed in time counts as such
    return p.returncode, out


def prepare(top: str, src, maxreg: int) -> dict | None:
    """Yosys and the netlist converter; an error entry, or None when the design is ready for nextpnr."""
    v = src or os.path.join(OUT, f"{top}.v")
    if src is None:
        open(v, "w").write(design(int(top[2:]), maxreg))
    rom = ("read_verilog -lib yosys/c10lp_m9k_bb.v; " if "$readmem" in open(v).read() else "")   # M8: a ROM -> M9K
    mem = (f"hierarchy -top {top}; proc; opt; memory -nomap; memory_libmap -lib yosys/c10lp_m9k.txt; " if rom else "")
    # a multiply ("*") goes to an embedded multiplier (yosys/c10lp_mul_map.v, M10)
    if re.search(r"[A-Za-z0-9_\])]\s*\*\s*[A-Za-z0-9_(]", open(v).read()):
        rom = (rom or "") + "read_verilog -lib yosys/c10lp_mul_bb.v; "
        mem = (mem or f"hierarchy -top {top}; proc; ") + ("opt -nodffe -nosdff; wreduce; techmap -map +/mul2dsp.v "
               "-map yosys/c10lp_mul_map.v -D DSP_A_MAXWIDTH=18 -D DSP_B_MAXWIDTH=18 -D DSP_A_MINWIDTH=2 "
               "-D DSP_B_MINWIDTH=2 -D DSP_NAME=\\$__MUL18X18 t:\\$mul; ")
    run(["yosys", "-q", "-p", f"{rom}read_verilog {v}; {mem}synth_intel -family cyclone10lp -nodsp -nobram -top {top};"
         f" write_json out/{top}.json"])
    rc, out = run([sys.executable, "nextpnr/c10lp_netlist.py", f"out/{top}.json", top, f"out/npnr_{top}.json", "--io",
                   "--out-le", "auto"])
    return {"status": "netlist: " + out.strip().splitlines()[-1][:120]} if rc else None


def attempt(top: str) -> tuple[dict, dict]:
    """One build and cross-check of a prepared design against the current database (read only): its result and the
    corrections the cross-check proves (refused hops, single-hop cell fixes)."""
    e = {}
    rc, out = run([sys.executable, "nextpnr/npnr_io.py", f"out/npnr_{top}.json", f"out/npnr_{top}_side.json", top,
                   "--region", "4,5,8,8;5,6,7,7;3,4,9,9;2,3,10,10", "--seeds", "20", "--rounds", "12"])
    roms = json.load(open(os.path.join(OUT, f"npnr_{top}_side.json"))).get("roms")
    tries = [(g, k) for g in ("1", "0") for k in range(6)][1:]
    for gen, skip in tries if rc and roms else ():
        # a ROM design that doesn't route: the next M9K site (c10lp_netlist.py C10LP_ROM_SKIP; the sites nearest the
        # output were congested for rom / rom2), then the library mode (C10LP_M9K_GENERAL=0: the address and data
        # cells where the library routes start and end; rom exact at two sites that way)
        env = dict(os.environ, C10LP_ROM_SKIP=str(skip), C10LP_M9K_GENERAL=gen)   # per subprocess: parallel threads
        run([sys.executable, "nextpnr/c10lp_netlist.py", f"out/{top}.json", top, f"out/npnr_{top}.json", "--io",
             "--out-le", "auto"], env=env)
        rc, out = run([sys.executable, "nextpnr/npnr_io.py", f"out/npnr_{top}.json", f"out/npnr_{top}_side.json", top,
                       "--region", "4,5,8,8;5,6,7,7;3,4,9,9;2,3,10,10", "--seeds", "8", "--rounds", "3"], env=env)
        if not rc:
            e["rom_site_skip"], e["rom_general"] = skip, gen
            break
    if rc:
        e["status"] = "no route: " + (out.strip().splitlines() or [""])[-1][:120]
        return e, {}
    # the Quartus-free verdict first (flow/certify.py), to test the claim: certified -> exact
    rc_c, out_c = run([sys.executable, "flow/certify.py", top])
    e["certified"] = rc_c == 0
    e["weak"] = [ln.strip()[6:][:160] for ln in out_c.splitlines() if ln.strip().startswith("weak:")][:8]
    rc, out = run([sys.executable, "flow/ycheck.py", f"out/{top}.json", top, "--fresh"])
    m = re.search(r"RCF errors (\d+).*branches honoured (\d+) / (\d+)", out)
    d = re.search(r"core bits differing (\d+)", out)
    e.update(rcf_errors=int(m[1]) if m else None, honoured=f"{m[2]}/{m[3]}" if m else None,
             differing=int(d[1]) - 1 if d else None,
             detail=next((ln for ln in out.splitlines() if ln.startswith("core bits")), "")[:300],
             not_honoured=[ln.strip()[:200] for ln in out.splitlines() if "not honoured" in ln][:3])
    e["status"] = "exact" if e.get("differing") == 0 and e.get("rcf_errors") == 0 else "differs"
    rp = os.path.join(OUT, f"ycheck_{top}_refused.json")
    ref = json.load(open(rp)) if os.path.exists(rp) else []
    if ref:
        # option B at the cross-check: hops Quartus refused, for hopfix.json (the model drops them, their LABs get own
        # tile types, and the pin path library is rebuilt: a refused hop can sit in an I/O path).  Not a hop of the pin
        # path library: those are Quartus's own corpus routes, legal; the error is about their context
        lib = json.load(open(os.path.join(OUT, "iopaths.json")))
        proven = {(a, b) for kind in ("input", "output") for p in lib[kind].values() for a, b in zip(p, p[1:])}
        # an error blamed on a library hop is about the hop after it (the error line's resource is the next one: D5
        # paths LE_BUFFER_X6_Y6 I31 -> C4_X6_Y2 I23 -> C4_X6_Y0 I44, the bottom-edge C4 continuation): refuse that one
        sys.path[:0] = [os.path.join(HERE, d_) for d_ in ("lib",)]
        import rcfforce as F_
        paths = [p_ for bl in F_.branches(open(os.path.join(OUT, f"ypnr_{top}.rcf")).read()).values() for p_, _d in bl]
        shifted, lib_bad = [], []
        for h in ref:
            if tuple(h) in proven:
                nxt = [[p_[i_ + 1], p_[i_ + 2]] for p_ in paths for i_ in range(len(p_) - 2)
                       if (p_[i_], p_[i_ + 1]) == tuple(h) and (p_[i_ + 1], p_[i_ + 2]) not in proven]
                shifted += nxt
                if not nxt:
                    lib_bad.append(h)             # the whole path is library: drop it from the library (below)
            else:
                shifted.append(h)
        ref = shifted
        fixes_ = {f"{u}->{v}": {"refused": True, "evidence": f"RCF error in the {top} cross-check"} for u, v in ref}
        # a library path Quartus refuses in a forced build (an error on its hops, all of them corpus hops): refused with
        # its own evidence, which the corpus-route rule (switchmodel allow_rcf_refused) doesn't lift, so iopaths.py
        # drops the path
        fixes_.update({f"{u}->{v}": {"refused": True, "evidence": f"library path refused in the {top} cross-check"}
                       for u, v in lib_bad})
        if fixes_:
            return e, fixes_

    if e["status"] == "differs" and e.get("rcf_errors") == 0:
        # a branch Quartus didn't honour without an RCF error: it left our route at some hop and rerouted (the D5
        # path LE_BUFFER_X6_Y6 I31 -> C4_X6_Y2 I23 -> C4_X6_Y0 I44 in 3 of 20 larger designs): that hop, refused
        div = {}
        for ln in out.splitlines():
            mm = re.match(r"\s*not honoured: .*?: ours (.*?); Quartus (.*)$", ln)
            if not mm:
                continue
            ours, theirs = mm[1].split(), mm[2].split()
            i = next((k for k, (a, b) in enumerate(zip(ours, theirs)) if a != b), min(len(ours), len(theirs)))
            if 0 < i < len(ours):
                div[f"{ours[i - 1]}->{ours[i]}"] = {"refused": True,
                                                    "evidence": f"not honoured in the {top} cross-check (Quartus left it)"}
        if div:
            return e, div
        return e, cell_fixes(top, e)
    return e, {}


def main() -> int:
    """Designs run in parallel (--jobs J, default 3; with npnr_io.py's 4 parallel seeds that is ~12 of 16 threads, the
    machine budget),
    in rounds: every pending design builds and cross-checks against the same database; then the corrections they prove
    are merged into hopfix.json and the library and database rebuilt once, and only the corrected designs run again
    (at most 6 rounds).  The database is never rebuilt while a design is building."""
    import concurrent.futures as cf
    args = sys.argv[1:]
    jobs = int(args[args.index("--jobs") + 1]) if "--jobs" in args else int(os.environ.get("DC_JOBS", "3"))
    if "--jobs" in args:
        i = args.index("--jobs")
        args = args[:i] + args[i + 2:]
    # the machine budget (80%, ~13 of 16 threads; memory machine-budget): designs x nextpnr seeds per design <= 12
    os.environ.setdefault("NPNR_PAR", str(max(1, 12 // jobs)))
    maxreg = 8
    if "--verilog" in args:
        # existing designs (examples/*.v), checked and corrected the same way: --verilog FILE TOP [FILE TOP ...]
        a = args[args.index("--verilog") + 1:]
        todo = [(a[i + 1], a[i]) for i in range(0, len(a) - 1, 2)]
    else:
        n = int(args[0]) if len(args) > 0 else 20
        s0 = int(args[1]) if len(args) > 1 else 100
        maxreg = int(args[2]) if len(args) > 2 else 8
        todo = [(f"rd{seed}", None) for seed in range(s0, s0 + n)]
    res = json.load(open(RES)) if os.path.exists(RES) else {}
    todo = [(t, src) for t, src in todo if not (t in res and src is None)]
    entries = {}
    with cf.ThreadPoolExecutor(jobs) as ex:
        prep = dict(zip([t for t, _ in todo], ex.map(lambda ts: prepare(ts[0], ts[1], maxreg), todo)))
    pending = []
    for t, _src in todo:
        if prep[t]:
            entries[t] = prep[t]
        else:
            pending.append(t)
            entries[t] = {}
    for rnd in range(6):
        if not pending:
            break
        with cf.ThreadPoolExecutor(jobs) as ex:
            results = dict(zip(pending, ex.map(attempt, pending)))
        merged, again = {}, []
        entries_prev = {t: dict(entries[t]) for t in pending}
        for t in pending:
            e, fixes = results[t]
            learned = entries[t].get("learned", [])
            first = entries[t].get("first_build")
            entries[t] = e
            if learned:
                e["learned"] = learned
            if rnd == 0 and e["status"] in ("exact", "differs"):
                e["first_build"] = e["status"]            # M6: exact on the first build, before any correction
                e["cert_first"] = e.get("certified")      # certify.py's verdict on the first build
                # the sources of the hops the cross-check corrected (certify's grade of the first build)
                cj = os.path.join(OUT, f"certify_{t}.json")
                if fixes and os.path.exists(cj):
                    hp = json.load(open(cj))["hops"]
                    e["wrong_tags"] = [hp.get(k, "?") for k in fixes]
                    sys.path[:0] = [os.path.join(HERE, "flow")]
                    import certify as CT
                    CT.record_keys(t, sorted(fixes))   # the corrected hops' keys are contradicted
            elif rnd > 0:
                for k_ in ("cert_first", "wrong_tags"):
                    if k_ in entries_prev.get(t, {}):
                        e[k_] = entries_prev[t][k_]
            elif first:
                e["first_build"] = first
            if fixes and rnd < 5:
                merged.update(fixes)
                e["learned"] = e.get("learned", []) + sorted(fixes)
                again.append(t)
        for t in pending:
            res[t] = entries[t]
            if entries[t].get("status") == "exact":       # certify.py's ledger: every hop of an exact design
                run([sys.executable, "flow/certify.py", "--record", t])
            print(f"{t}: {entries[t].get('status')} {entries[t].get('honoured', '')} {entries[t].get('differing', '')}",
                  flush=True)
        json.dump(res, open(RES, "w"), indent=1)
        if merged:
            fp = os.path.join(OUT, "hopfix.json")
            fix = json.load(open(fp))
            # frozen entries: a correction already in the table is never replaced by one of the other kind (cells vs
            # refused: the loop once overwrote a proved cell correction with a refusal learnt on another route); the
            # clash goes to hopfix_conflicts.json for review, and a design that needs it stays not exact
            cfp = os.path.join(OUT, "hopfix_conflicts.json")
            conf = json.load(open(cfp)) if os.path.exists(cfp) else {}
            for k, v in merged.items():
                old = fix.get(k)
                if isinstance(old, dict) and isinstance(v, dict) and bool(old.get("refused")) != bool(v.get("refused")):
                    conf.setdefault(k, {"kept": old, "proposed": []})["proposed"].append(v)
                    continue
                fix[k] = v
            if conf:
                json.dump(conf, open(cfp, "w"), indent=1)
            json.dump(fix, open(fp, "w"), indent=1)
            run([sys.executable, "mapping/iopaths.py"])
            run(["nextpnr/build_chipdb.sh"])
            print(f"round {rnd}: {len(merged)} corrections merged, database rebuilt; {len(again)} designs again",
                  flush=True)
        pending = again
    for t, e in entries.items():
        res[t] = e
    json.dump(res, open(RES, "w"), indent=1)
    st = [r.get("status", "").split(":")[0] for r in res.values()]
    print({s: st.count(s) for s in set(st)})
    return 0


if __name__ == "__main__":
    sys.exit(main())

def design4(seed: int) -> str:
    """F1 (#98), arithmetic: 1-3 blocks, each one of: a counter (+1), an accumulator (+ pins), a down-counter (- pins),
    or a comparison (a counter against pins, the result registered); widths 4..20; some with a clock enable or a
    synchronous load / clear from a pin. Q is the parity of a few bits of every block (so each chain is observable)."""
    rnd = random.Random(seed ^ 0xA417)
    pins = ["A", "B", "C", "D"]
    lines = [f"// random design {seed}, generator 4 (mapping/designcheck.py design4: arithmetic)",
             f"module rd{seed}(input wire K, input wire A, input wire B, input wire C, input wire D, output wire Q);"]
    obs = []
    for b in range(rnd.randint(1, 3)):
        w = rnd.randint(*map(int, os.environ.get("SV_W4", "4,20").split(",")))   # SV_W4="lo,hi": chain widths
        kind = rnd.choice(["cnt", "acc", "sub", "cmp"])
        r = f"s{b}"
        lines.append(f"  reg [{w - 1}:0] {r} = 0;")
        k = rnd.randint(1, 4)
        op = "{" + ", ".join(rnd.sample(pins, k)) + "}"
        nxt = {"cnt": f"{r} + 1'b1", "acc": f"{r} + {op}", "sub": f"{r} - {op}", "cmp": f"{r} + 1'b1"}[kind]
        ctl = rnd.choice([None, "en", "load", "sclr"])
        cp = rnd.choice(pins)
        if ctl == "en":
            body = f"if ({cp}) {r} <= {nxt};"
        elif ctl == "load":
            body = f"if ({cp}) {r} <= {w}'d{rnd.randint(0, 2 ** min(w, 16) - 1)}; else {r} <= {nxt};"
        elif ctl == "sclr":
            body = f"if ({cp}) {r} <= 0; else {r} <= {nxt};"
        else:
            body = f"{r} <= {nxt};"
        lines.append(f"  always @(posedge K) {body}")
        if kind == "cmp":
            lines.append(f"  reg c{b} = 0;")
            lines.append(f"  always @(posedge K) c{b} <= {r} < {{{op}, {w - k}'d{rnd.randint(0, 2 ** min(w - k, 12) - 1)}}};"
                         if w > k else f"  always @(posedge K) c{b} <= {r} < {op};")
            obs.append(f"c{b}")
        obs += [f"{r}[{i}]" for i in sorted(rnd.sample(range(w), min(w, rnd.randint(1, 3))))]
    lines.append(f"  assign Q = {' ^ '.join(obs)};")
    lines.append("endmodule")
    return "\n".join(lines) + "\n"


def design5(seed: int) -> str:
    """#100: arithmetic as real designs use it (the UART of #96), which design4 seldom makes: sums that other logic reads
    without a register between, in long chains.  1-2 blocks, widths SV_W5 (default 8,36), each one of: a timer (counts down, reloads when it
    reaches zero: logic reads every bit), an adder of two shift registers whose sums go into LUTs, a counter with the sum
    behind a multiplexer, and a phase accumulator whose sum is mixed before it is stored.  Every bit reaches Q."""
    rnd = random.Random(seed ^ 0x5A17)
    pins = ["A", "B", "C", "D"]
    lines = [f"// random design {seed}, generator 5 (mapping/designcheck.py design5: unregistered sums)",
             f"module rd{seed}(input wire K, input wire A, input wire B, input wire C, input wire D, output reg Q);", "  initial Q = 0;"]
    if rnd.random() < 0.15:                              # a blinker: the output is a register of the chain itself
        w = rnd.randint(*map(int, os.environ.get("SV_W5", "8,36").split(",")))
        lines[1] = lines[1].replace("output reg Q", "output wire Q")
        lines[2:] = [f"  reg [{w - 1}:0] r = 0;", f"  always @(posedge K) if (A) r <= r + {rnd.choice(['1', '{B, 1' + chr(39) + 'b1}', '3'])};", f"  assign Q = r[{w - 1}];", "endmodule"]
        return "\n".join(lines) + "\n"
    obs = []
    for b in range(rnd.randint(1, 2)):
        w = rnd.randint(*map(int, os.environ.get("SV_W5", "8,36").split(",")))
        kind = rnd.choice(["timer", "add", "mux", "mix"])
        r, s_, m = f"r{b}", f"s{b}", w - 1
        p, q = rnd.sample(pins, 2)
        const = f"{w}'d{rnd.randint(1, 2 ** min(w, 24) - 1)}"
        # #114: four in ten start at a random value: their registers that start at 1 are stored inverted
        start = f"{w}'d{rnd.randint(1, 2 ** min(w, 24) - 1)}" if rnd.random() < 0.4 else "0"
        lines += [f"  reg [{m}:0] {r} = {start};", f"  reg o{b} = {rnd.choice('001')};"]
        if kind == "timer":
            lines += [f"  reg t{b} = 0;", f"  wire z{b} = {r} == 0;",
                      f"  always @(posedge K) begin {r} <= z{b} ? {const} : {r} - 1'b1; t{b} <= t{b} ^ z{b}; o{b} <= t{b} ^ ({r}[{m}] & {p}); end"]
        elif kind == "add":
            lines += [f"  reg [{m}:0] y{b} = 0;", f"  wire [{m}:0] {s_} = {r} + y{b};",
                      f"  always @(posedge K) begin {r} <= {{{r}, {p}}}; y{b} <= {{y{b}, {q}}}; o{b} <= ^{s_}; end"]
        elif kind == "mux":
            lines += [f"  wire [{m}:0] {s_} = {r} + {{{p}, 1'b1}};",
                      f"  always @(posedge K) begin {r} <= {q} ? {s_} : {{{r}, {p}}}; o{b} <= ^{r}; end"]
        else:
            lines += [f"  wire [{m}:0] {s_} = {r} + {const};",
                      f"  always @(posedge K) begin {r} <= {s_} ^ {{{s_}, {p}}}; o{b} <= ^{r}; end"]
        obs.append(f"o{b}")
    lines += [f"  always @(posedge K) Q <= {' ^ '.join(obs)};", "endmodule"]
    return "\n".join(lines) + "\n"
