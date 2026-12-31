#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#106: validate strict ROMs: random designs with one 512x9 ROM through the whole strict flow (flow/design.py --strict: route,
certify, decode from the bits, prove equivalent), then Quartus's build of the same placement and routing (flow/ycheck.py).

  C10LP_GOALD=1 C10LP_ENTRY106=1 romval.py N SEED0 [--jobs J]   -> $RV_RES (default out/romval.json), one record per design

Design i sits at the (SEED0 + i)-th ready site (out/m9k_strict.json), so consecutive seeds cover them all.  Random per design (RV_PARTIAL=1: with fewer address pins connected, partial()):
contents, address source (counter, counter with a pin, shift register), and a readout in which every data bit is read and has a
place of its own, so that any swapped or missing bit changes the function (a rotation by 3 or 6 would leave bits unread: Quartus
drops those and packs the others onto other pins, so its build can't be compared).  A certified design that differs although Quartus
followed every branch of our routing is a false certificate: exit code 1.  With a branch not honoured it is "not compared"."""
import concurrent.futures as cf
import json
import os
import random
import re
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(HERE, "out")
RES = os.environ.get("RV_RES", os.path.join(OUT, "romval.json"))


def partial(rnd: random.Random) -> tuple:
    """RV_PARTIAL=1: (words, address expression) of a ROM that leaves address pins unconnected: 16 to 256 words, or 512 words
    with one to five address bits tied to 0 or 1."""
    n = rnd.randrange(4, 9)
    if rnd.random() < 0.5:
        return 1 << n, f"a[{n - 1}:0]"
    tied, k, bits = set(rnd.sample(range(9), 9 - n)), 0, []
    for i in range(9):
        bits.append(f"1'b{rnd.randrange(2)}" if i in tied else f"a[{k}]")
        k += i not in tied
    return 512, "{" + ", ".join(reversed(bits)) + "}"


def source(top: str, rnd: random.Random, words: int = 512, addr: str = "a") -> str:
    step = rnd.choice(["a + 1", "a + {8'd0, A}", "{a[7:0], ~(a[8] ^ a[4])}", "{a[7:0], ~(a[8] ^ a[4] ^ B)}"])
    rot, t1, t2 = rnd.choice([1, 2, 4, 5, 7, 8]), *rnd.sample(range(9), 2)
    mix = rnd.choice(["^ q", "^ (q & {9{~C}})", "+ q"])
    return f"""module {top}(input wire K, input wire A, input wire B, input wire C, input wire D, output reg Q);
  reg [8:0] mem [0:{words - 1}];
  initial $readmemh("out/{top}.hex", mem);
  reg [8:0] a = 0;
  reg [8:0] q;
  reg [8:0] s = 0;
  always @(posedge K) begin
    a <= {step};
    q <= mem[{addr}];
    s <= {{s[{8 - rot}:0], s[8:{9 - rot}]}} {mix};
    Q <= s[{t1}] {rnd.choice(['&', '|', '^'])} {rnd.choice(['', '~'])}s[{t2}];
  end
endmodule
"""


def box(site: str) -> str:
    x, y = map(int, re.findall(r"\d+", site))
    clip = lambda x0, y0, x1, y1: f"{max(1, x0)},{max(1, y0)},{min(40, x1)},{min(28, y1)}"  # noqa: E731
    return f"{clip(x - 8, y - 4, x + 8, y + 4)};{clip(1, 1, x + 8, y + 6)}"


def one(site: str, seed: int) -> dict:
    top, rnd, t0 = f"rv{seed}", random.Random(seed), time.time()
    size, addr = partial(rnd) if os.environ.get("RV_PARTIAL") == "1" else (512, "a")
    words = [rnd.randrange(512) for _ in range(size)]
    open(os.path.join(OUT, f"{top}.hex"), "w").write("\n".join(f"{w:03x}" for w in words) + "\n")
    open(os.path.join(OUT, f"{top}.v"), "w").write(source(top, rnd, size, addr))
    rec = {"site": site, "certified": False, "identical": None, **({"words": size, "address": addr} if addr != "a" else {})}
    env = dict(os.environ, C10LP_ROM_SITE=site, C10LP_ROM_TRIES="1", C10LP_REGIONS=box(site), C10LP_OUT_REGION="4,5,8,8", NPNR_PAR="2",
               C10LP_SEEDS="4", C10LP_ROUNDS="4")

    def run(*cmd):
        try:
            p = subprocess.run([sys.executable, *cmd], cwd=HERE, env=env, capture_output=True, text=True, timeout=1800)
            return p.returncode, p.stdout + p.stderr
        except subprocess.TimeoutExpired:
            return -1, "time-out"
    rc, o = run("flow/design.py", f"out/{top}.v", top, "--strict", "--no-check")
    rec["seconds"] = round(time.time() - t0)
    rec["certified"] = rc == 0 and "STRICT: certified by construction" in o and "EQUIVALENT (" in o and "REFUSED" not in o
    if not rec["certified"]:
        why = [ln for ln in o.splitlines() if "REFUSED" in ln or "Error" in ln or "error" in ln or "not measured" in ln or "fails" in ln]
        rec["why"] = " | ".join(why[-3:])[-500:] or o[-300:]
        return rec
    rc, o = run("flow/ycheck.py", f"out/{top}.json", top, "--fresh")
    h, d = re.search(r"branches honoured (\d+) / (\d+)", o), re.search(r"core bits differing.*", o)
    rec["honoured"] = h and [int(h[1]), int(h[2])]
    if h and d and h[1] == h[2]:                         # no comparison isn't a difference: "identical" stays None
        rec["identical"] = "whole file: identical to Quartus's except the RCF-mode bit" in o
    if not rec["identical"]:
        rec["why"] = d[0][:300] if d else o[-300:]
    return rec


def main() -> int:
    n, s0 = int(sys.argv[1]), int(sys.argv[2])
    jobs = int(sys.argv[sys.argv.index("--jobs") + 1]) if "--jobs" in sys.argv else 3
    if any(os.environ.get(k) != "1" for k in ("C10LP_GOALD", "C10LP_ENTRY106")):
        raise SystemExit("romval: set C10LP_GOALD=1 and C10LP_ENTRY106=1 (the ROM support is off by default)")
    ready = [s for s, x in json.load(open(os.path.join(OUT, "m9k_strict.json")))["sites"].items() if x["ready"]]
    got = json.load(open(RES)) if os.path.exists(RES) else {}
    with cf.ThreadPoolExecutor(jobs) as ex:
        todo = {ex.submit(one, ready[s % len(ready)], s): s for s in range(s0, s0 + n) if f"rv{s}" not in got}
        for f in cf.as_completed(todo):
            r = got[f"rv{todo[f]}"] = f.result()
            print(f"rv{todo[f]} {r['site']}: " + ("certified, " + {True: "IDENTICAL", False: "DIFFERENT", None: "not compared"}[r["identical"]]
                  if r["certified"] else "not certified") + f", {r['seconds']} s {r.get('why', '')}"[:260], flush=True)
            json.dump(got, open(RES, "w"), indent=0, sort_keys=True)
    cert = [r for r in got.values() if r["certified"]]
    false = [k for k, r in got.items() if r["certified"] and r["identical"] is False]
    print(f"{len(got)} designs, {len(cert)} certified, {sum(r['identical'] is True for r in cert)} identical, "
          f"{sum(r['identical'] is None for r in cert)} not compared, {len(false)} false certificates {false}; "
          f"sites with an identical design: {len({r['site'] for r in cert if r['identical']})} of {len(ready)}")
    return 1 if false else 0


if __name__ == "__main__":
    sys.exit(main())
