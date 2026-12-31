#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Goal C, C3: the composition test set.  A fixed list of designs that combine many measured switches at once, each
built strictly and every certified file cross-checked by Quartus (bit-identical required: C3 holds when no certified
file of the set differs).  Unlike the validation rounds' random designs, each design here stresses one kind of
composition on purpose:

  examples   the hand-written examples (pins, lock, counters with enable / async clear / sync clear)
  dense      16 registers, each LUT fed by 3 other registers and an input: LAB lines shared by many LEs at once
  fanout     one input driving every register (a net with ~24 sinks across LABs)
  chain      a 32-stage LFSR: a long path of registers, LAB to LAB (R4 / C4 continuations, corners)
  ctl        three control sets in one design (two enables and a sync clear): LAB control muxes side by side
  xbar       every register fed by 4 random registers far apart in the list (crossing routes, high congestion)
  mix        a counter with enable next to random logic reading its bits (carry chain beside general routing)

The list is fixed (same seeds every run), so the set doubles as a regression test.
  c3set.py [--jobs J] [--only NAME,...]        -> out/c3set.json; summary with --summary
"""
import json
import os
import random
import sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping")]
OUT = os.path.join(HERE, "out")
RES = os.environ.get("C3_RES", os.path.join(OUT, "c3set.json"))
HDR = "module {top}(input wire K, input wire A, input wire B, input wire C, input wire D, output wire Q);"


def _mod(top, body, comment):
    return "\n".join([f"// C3 composition test set: {comment} (mapping/c3set.py)", HDR.format(top=top), *body,
                      "endmodule"]) + "\n"


def dense(top, seed):
    rnd = random.Random(seed)
    n = 16
    body = [f"  reg [{n - 1}:0] r = 0;"]
    for i in range(n):
        a, b, c = rnd.sample([j for j in range(n) if j != i], 3)
        x = rnd.choice("ABCD")
        body.append(f"  always @(posedge K) r[{i}] <= (r[{a}] ^ r[{b}]) | (~r[{c}] & {x});")
    body.append("  assign Q = ^r;")
    return _mod(top, body, "dense LAB-line sharing")


def fanout(top, seed):
    rnd = random.Random(seed)
    n = 24
    body = [f"  reg [{n - 1}:0] r = 0;"]
    for i in range(n):
        body.append(f"  always @(posedge K) r[{i}] <= A {rnd.choice(['^', '&', '|'])} r[{(i + rnd.randint(1, n - 1)) % n}];")
    body.append("  assign Q = r[0] ^ r[23];")
    return _mod(top, body, "one input to every register")


def chain(top, seed):
    taps = {1: (31, 21, 1, 0), 2: (31, 27, 5, 2)}[seed]    # maximal-length 32-bit LFSR taps (x^32 + ...)
    # XNOR feedback, starting at 0: until 2026-12-31 it started at 32'h1, which the device doesn't do; both designs were certified
    # and identical to Quartus's build, and wrong (#108)
    body = ["  reg [31:0] s = 0;",
            f"  always @(posedge K) s <= {{s[30:0], ~(s[{taps[0]}] ^ s[{taps[1]}] ^ s[{taps[2]}] ^ s[{taps[3]}] ^ A)}};",
            "  assign Q = s[31];"]
    return _mod(top, body, "a 32-stage register chain")


def ctl(top, seed):
    rnd = random.Random(seed)
    body = ["  reg [5:0] p = 0;", "  reg [5:0] q = 0;", "  reg [5:0] z = 0;"]
    for i in range(6):
        body.append(f"  always @(posedge K) if (A) p[{i}] <= p[{(i + 1) % 6}] ^ {rnd.choice(['B', 'D', 'q[0]'])};")
        body.append(f"  always @(posedge K) if (B) q[{i}] <= q[{(i + 5) % 6}] | p[{rnd.randrange(6)}];")
        body.append(f"  always @(posedge K) if (C) z[{i}] <= 1'b0; else z[{i}] <= z[{(i + 1) % 6}] ^ q[{rnd.randrange(6)}];")
    body.append("  assign Q = p[0] ^ q[0] ^ z[0];")
    return _mod(top, body, "three control sets side by side")


def xbar(top, seed):
    rnd = random.Random(seed)
    n = 20
    body = [f"  reg [{n - 1}:0] r = 0;"]
    for i in range(n):
        src = rnd.sample([j for j in range(n) if abs(j - i) > 4], 4)
        body.append(f"  always @(posedge K) r[{i}] <= (r[{src[0]}] & r[{src[1]}]) ^ (r[{src[2]}] | r[{src[3]}]) ^ "
                    f"{rnd.choice('ABCD')};")
    body.append("  assign Q = r[0];")
    return _mod(top, body, "crossing routes")


def mix(top, seed):
    rnd = random.Random(seed)
    body = ["  reg [11:0] c = 0;", "  reg [7:0] r = 0;", "  always @(posedge K) if (A) c <= c + 1;"]
    for i in range(8):
        a, b = rnd.sample(range(12), 2)
        body.append(f"  always @(posedge K) r[{i}] <= (c[{a}] ^ r[{(i + 3) % 8}]) | (c[{b}] & {rnd.choice('BCD')});")
    body.append("  assign Q = r[0] ^ c[11];")
    return _mod(top, body, "a counter beside random logic")


def designs():
    """The fixed list: name -> Verilog source."""
    out = {}
    for ex in ("pins", "lock", "cnt_en", "cnt_clr", "cnt_sclr"):
        out[ex] = open(os.path.join(HERE, "examples", f"{ex}.v")).read()
    for gen, seeds in ((dense, (1, 2, 3)), (fanout, (1, 2)), (chain, (1, 2)), (ctl, (1, 2)), (xbar, (1, 2, 3)),
                       (mix, (1, 2))):
        for s in seeds:
            top = f"c3_{gen.__name__}{s}"
            out[top] = gen(top, s)
    return out


def summary(res):
    cert = [k for k, v in res.items() if v.get("certified")]
    ident = [k for k in cert if v_ok(res[k])]
    bad = [k for k in cert if res[k].get("false_certificate")]
    unver = [k for k in cert if res[k].get("unverified")]
    return (f"C3 set: {len(res)} designs, {len(cert)} strict-certified; Quartus cross-check bit-identical "
            f"{len(ident)}/{len(cert)}; differing {len(bad)}{': ' + ', '.join(bad) if bad else ''}"
            + (f"; cross-check didn't run: {', '.join(unver)}" if unver else "")
            + f"; refused: {', '.join(k for k in res if k not in cert) or 'none'}")


def v_ok(r):
    return r.get("identical") and r.get("equivalent")


def main() -> int:
    a = sys.argv[1:]
    res = json.load(open(RES)) if os.path.exists(RES) else {}
    if "--summary" in a:
        print(summary(res))
        return 0
    import strictval as SV
    jobs = int(a[a.index("--jobs") + 1]) if "--jobs" in a else 4
    ds = designs()
    if "--only" in a:
        keep = a[a.index("--only") + 1].split(",")
        ds = {k: v for k, v in ds.items() if k in keep}
    if "--write" in a:                                    # just the sources, for review
        os.makedirs(os.path.join(OUT, "c3"), exist_ok=True)
        for k, v in ds.items():
            open(os.path.join(OUT, "c3", f"{k}.v"), "w").write(v)
        return 0
    regs = json.load(open(os.path.join(OUT, "regionscore.json")))

    def one(item):
        top, src = item
        rec = SV.run_design(top, src, regs)
        if top.startswith("c3_"):
            SV.stash(top, RES)
        return top, rec

    with ThreadPoolExecutor(jobs) as ex:
        for top, rec in ex.map(one, ds.items()):
            res[top] = rec
            json.dump(res, open(RES, "w"), indent=1)
            print(top, "certified" if rec.get("certified") else "refused",
                  ("identical" if rec.get("identical") else "DIFFERS" if rec.get("false_certificate") else "")
                  if rec.get("certified") else "", flush=True)
    print(summary(res))
    return 0


if __name__ == "__main__":
    sys.exit(main())
