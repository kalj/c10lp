#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Electrical design-rule check on a decoded design (#90).  Independent track (checks/): written from
docs/FASM_NAMES.md, the README glossary and docs/RESULTS.md, not from the main flow's code.  It uses no
feature-bit table: it reads only WHAT is switched on (FASM v2 lines), never which bits do it.

  drc.py FILE.fasm [...]        exit 0: no error findings; 1: findings; 2: unreadable input
  drc.py --json FILE.fasm       findings as JSON
  drc.py --raw-apart FILE.fasm  RAW.* lines are counted apart (not E8), so a file from the standard / developer
                                flow still gets the other rules' verdict (#89); such a file is never "clean":
                                exit 1 if it has any RAW line

Rules (SPEC.md has the reasoning; E = error, W = warning):
  E1 two-drivers      a wire, LE input port or control-mux output with two different sources switched on
  E2 floating-source  a wire that is read (by a PIP, an LE input or a control mux) and has no path back to a driver
  E3 driven-driver    a primary driver (LE_BUFFER, IO_DATAIN, LOCAL_LINE) used as the destination of a PIP; an output
                      select of an LE (OSEL.SECOND_PATH<p>) that would drive a buffer outside the LE's own pair
  E4 dead-le-output   an LE output (LE_BUFFER or LOCAL_LINE) is read, but that LE has neither a LUT nor a register
  E5 undriven-input   a LUT's function depends on an input with nothing switched onto it (and no carry / feedback)
  E6 no-clock         an LE with a register in a LAB with no clock switched on
  E7 no-control       an LE using ENA / SCLR / CLRN in a LAB whose control mux for it has no source
  E9 carry-chain      an LE takes the carry (CIN.CHAIN) but the LE before it in the chain has no LUT, or the chain
                      crosses a LAB boundary that is not in carry_boundaries.json
  E8 unknown-feature  a line this checker cannot interpret (fail closed), or a RAW.* bit
  W1 unused-input     a source is switched onto a LUT input the function does not depend on
  W2 stub             a routing wire is driven and nothing reads it
"""
from __future__ import annotations

import collections
import json
import re
import os
import sys

WIRE = re.compile(r"^[A-Z0-9_]+_X\d+_Y\d+_N\d+_I\d+$")
LEF = re.compile(r"^LAB_X(\d+)_Y(\d+)\.LE(\d+)\.(.+)$")
XY = re.compile(r"_X(\d+)_Y(\d+)_N\d+_I(\d+)$")
PRIMARY = ("LE_BUFFER_", "IO_DATAIN_", "LOCAL_LINE_")
CLOCK_ROOT = ("GLOBAL_CLK_H_",)                  # the clock tree's root on this die (FASM_NAMES: clock path)
PORT = {0: "DATAC", 1: "DATAD", 2: "DATAB", 3: "DATAA"}           # FASM_NAMES: PERM value -> physical input
IGNORED = re.compile(r"^(CFG\.|BASELINE\.|CLOCK\.|OUTPATH\.|PERIPH\.)")   # bundles with no electrical model here


def parse(text: str):
    """-> (pips {dest: set(src)}, les {(x, y, n): {...}}, labs {(x, y): set(flags)}, unknown [line])."""
    pips = collections.defaultdict(set)
    les = collections.defaultdict(lambda: {"flags": set(), "ports": collections.defaultdict(set), "ctrl": set()})
    labs = collections.defaultdict(set)
    unknown = []
    for raw in text.splitlines():
        line = raw.split("#")[0].strip()
        line = re.sub(r"\{.*?\}", "", line).strip()               # annotations change no bits
        if not line:
            continue
        name, _, val = (s.strip() for s in line.partition("="))
        m = LEF.match(name)
        if m:
            le = les[(int(m[1]), int(m[2]), int(m[3]))]
            f = m[4]
            if f.startswith("LUT.INIT"):
                le["init"] = int(val.split("'h")[1], 16)
            elif f.startswith("LUT.PERM"):
                b = val.split("'b")[1].zfill(8)
                le["perm"] = [int(b[6 - 2 * k:8 - 2 * k], 2) for k in range(4)]     # logical k -> physical code
            elif f.split(".")[0] in PORT.values() and WIRE.match(f.split(".", 1)[1]):
                le["ports"][f.split(".")[0]].add(f.split(".", 1)[1])
            elif f.startswith("CTRL."):
                le["ctrl"].add(f[5:])
            elif f in ("USED", "FFPAIR", "FEEDBACK", "OSEL.DIRECT_LINE", "CIN.CHAIN") or f.startswith("OSEL.SECOND_PATH"):
                le["flags"].add(f)
            else:
                unknown.append(raw)
            continue
        m = re.match(r"^LAB_X(\d+)_Y(\d+)\.CLKDIRECT$", name)
        if m:
            labs[(int(m[1]), int(m[2]))].add("CLKDIRECT")
            continue
        if IGNORED.match(name):
            continue
        d, _, s = name.partition(".")
        if WIRE.match(d) and WIRE.match(s) and not val:
            pips[d].add(s)
            continue
        unknown.append(raw)
    return pips, les, labs, unknown


def carry_boundaries() -> set:
    p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "carry_boundaries.json")
    return {tuple(b) for b in json.load(open(p))["boundaries"]}


def carry_prev(k):
    """The LE whose carry-out LE k reads (#90, Tycho 2026-12-29): slot N - 2, or for slot 0 slot 30 of the LAB above."""
    x, y, n = k
    return (x, y, n - 2) if n else (x, y + 1, 30)


def depends(init: int, k: int) -> bool:
    return any((init >> j & 1) != (init >> (j ^ (1 << k)) & 1) for j in range(16))


def le_of(wire: str):
    m = XY.search(wire)
    if wire.startswith("LOCAL_LINE_"):
        return (int(m[1]), int(m[2]), 2 * int(m[3]))              # local line j belongs to LE 2j (SPEC.md, assumption A2)
    return (int(m[1]), int(m[2]), int(m[3]) & ~1)                 # LE_BUFFER I = n or n + 1 belongs to LE n (A1)


def check(text: str, raw_apart: bool = False) -> list[dict]:
    pips, les, labs, unknown = parse(text)
    out = []
    add = lambda rule, sev, where, why: out.append({"rule": rule, "severity": sev, "where": where, "why": why})
    for ln in unknown:
        if raw_apart and ln.split("#")[0].strip().startswith("RAW."):
            add("R0 raw-bit", "R", ln.strip(), "a bit no feature names (counted apart: --raw-apart)")
            continue
        add("E8 unknown-feature", "E", ln.strip(), "not interpretable: refused")
    readers = collections.defaultdict(list)                       # wire -> who reads it
    for d, ss in pips.items():
        if len(ss) > 1:
            add("E1 two-drivers", "E", d, f"sources {sorted(ss)}")
        if d.startswith(PRIMARY):
            add("E3 driven-driver", "E", d, f"a driver is the destination of {sorted(ss)}")
        for s in ss:
            readers[s].append(d)
    for k, le in les.items():
        nm = f"LAB_X{k[0]}_Y{k[1]}.LE{k[2]}"
        for p, ss in le["ports"].items():
            if len(ss) > 1:
                add("E1 two-drivers", "E", f"{nm}.{p}", f"sources {sorted(ss)}")
            for s in ss:
                readers[s].append(f"{nm}.{p}")
    # E2: live wires = reachable forward from a driver
    live, memo = set(), {}

    def is_live(w, depth=0):
        if w in memo:
            return memo[w]
        if w.startswith(PRIMARY) or w.startswith(CLOCK_ROOT):
            memo[w] = True
            return True
        memo[w] = False                                           # a loop with no driver is not live
        r = depth < 400 and any(is_live(s, depth + 1) for s in pips.get(w, ()))
        memo[w] = r
        return r
    for w in sorted(readers):
        if not is_live(w):
            add("E2 floating-source", "E", w, f"read by {sorted(set(readers[w]))[:3]} with no path back to a driver")
    # E4: an LE output that is read needs something in that LE
    for w in sorted(readers):
        if w.startswith(("LE_BUFFER_", "LOCAL_LINE_")):
            le = les.get(le_of(w))
            if le is None or ("init" not in le and "FFPAIR" not in le["flags"]):
                add("E4 dead-le-output", "E", w, "read, but its LE has neither a LUT nor a register")
    # W2: driven and unread
    for d in sorted(pips):
        if d not in readers and not d.startswith(("LAB_CONTROL_MUX_", "BLOCK_INPUT_MUX_", "BLK_CLK_BUF_")):
            add("W2 stub", "W", d, "driven, read by nothing")
    ctl_lab = collections.defaultdict(set)
    clk_lab = set()
    for d in pips:
        m = XY.search(d)
        if d.startswith("LAB_CONTROL_MUX_"):
            ctl_lab[(int(m[1]), int(m[2]))].add(d)
        if d.startswith("BLK_CLK_BUF_"):
            clk_lab.add((int(m[1]), int(m[2])))
    feeds_chain = {carry_prev(k) for k, le in les.items() if "CIN.CHAIN" in le["flags"]}
    bnd = None
    for k, le in sorted(les.items()):
        nm = f"LAB_X{k[0]}_Y{k[1]}.LE{k[2]}"
        fl = le["flags"]
        if "CIN.CHAIN" in fl:
            pv = carry_prev(k)
            if pv not in les or "init" not in les[pv]:
                add("E9 carry-chain", "E", nm, f"takes the carry of LE{pv[2]} at X{pv[0]}Y{pv[1]}, which has no LUT")
            if k[2] == 0:
                bnd = carry_boundaries() if bnd is None else bnd
                if (k[0], k[1] + 1) not in bnd:               # listed by the upper LAB (carry_boundaries.json)
                    add("E9 carry-chain", "E", nm, "the chain crosses a LAB boundary with no Quartus evidence")
        for f in fl:
            if f.startswith("OSEL.SECOND_PATH"):
                p_ = f[len("OSEL.SECOND_PATH"):]
                if p_ not in ("0", "1"):                          # drives LE_BUFFER I<N + p>: its own pair only
                    add("E3 driven-driver", "E", nm, f"{f}: would drive LE_BUFFER I{k[2]}+{p_}, outside the LE's own pair")
        if "init" in le:
            perm = le.get("perm")
            if perm is None or sorted(perm) != [0, 1, 2, 3]:
                add("E8 unknown-feature", "E", nm, f"LUT without a valid input permutation ({perm})")
                continue
            free = []
            for kk in range(4):
                p = PORT[perm[kk]]
                dep, drv = depends(le["init"], kk), bool(le["ports"].get(p))
                if dep and not drv:
                    if "CIN.CHAIN" in fl and p in ("DATAC", "DATAD"):
                        continue                                  # carry LE: c from the chain, d reads 1 by design (#98)
                    if k in feeds_chain and p == "DATAD":
                        continue                                  # a chain start: arithmetic too, no CIN.CHAIN (A4)
                    free.append(p)
                if drv and not dep:
                    add("W1 unused-input", "W", f"{nm}.{p}", "a source is switched on; the function ignores it")
            if "FEEDBACK" in fl:
                # the LE's own register reaches DATAC over the internal feedback path (RESULTS.md; A3)
                if "FFPAIR" not in fl:
                    add("E5 undriven-input", "E", f"{nm}.DATAC", "FEEDBACK is on, but the LE has no register")
                elif le["ports"].get("DATAC") or "CIN.CHAIN" in fl:
                    add("E1 two-drivers", "E", f"{nm}.DATAC", "FEEDBACK is on and another source is switched onto DATAC")
                else:
                    free = [p for p in free if p != "DATAC"]
            for p in free:
                add("E5 undriven-input", "E", f"{nm}.{p}", f"INIT 0x{le['init']:04X} depends on it; nothing is switched on")
        if "FFPAIR" in fl and (k[0], k[1]) not in clk_lab and "CLKDIRECT" not in labs.get((k[0], k[1]), ()):
            add("E6 no-clock", "E", nm, "a register in a LAB with no clock switched on")
        if le["ctrl"] and not ctl_lab.get((k[0], k[1])):
            add("E7 no-control", "E", nm, f"uses {sorted(le['ctrl'])}; the LAB's control mux has no source")
        if any(f.startswith("OSEL") for f in fl) and "init" not in le and "FFPAIR" not in fl:
            add("E4 dead-le-output", "E", nm, "an output select is on; the LE has neither a LUT nor a register")
    return out


def main() -> int:
    ra = "--raw-apart" in sys.argv
    a = [x for x in sys.argv[1:] if x not in ("--json", "--raw-apart")]
    if not a:
        print(__doc__)
        return 2
    bad = 0
    res = {}
    for p in a:
        f = check(open(p).read(), ra)
        res[p] = f
        e = [x for x in f if x["severity"] == "E"]
        raw = [x for x in f if x["severity"] == "R"]
        bad += bool(e) or bool(raw)
        if "--json" not in sys.argv:
            c = collections.Counter(x["rule"] for x in f)
            print(f"{p}: {len(e)} errors, {len(f) - len(e) - len(raw)} warnings"
                  + (f", {len(raw)} raw bits (apart)" if ra else "") + f" {dict(c)}")
            for x in e[:20]:
                print(f"  {x['rule']}: {x['where']}: {x['why']}")
    if "--json" in sys.argv:
        json.dump(res, sys.stdout, indent=1)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
