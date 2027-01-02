#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""nextpnr for designs with I/O cells (c10lp_netlist.py --io): place and route, and when no seed routes, narrow the
LAB sets of the pin-fed LUTs (C10LP_CELL_REGIONS) and try again.

Each round runs up to SEEDS nextpnr seeds (router1, which names the net it can't route).  If none routes, a place-only
run with the last seed shows where that net's ends were placed; the pin-fed cell among them loses the LAB it sat in
(the placer prefers the nearest LAB, which may have no route onward to the rest), and the next round starts.  On
success the result goes through npnr2asm.py.

  npnr_io.py NETLIST.json SIDECAR.json TOP [--region x0,y0,x1,y1[;x0,y0,x1,y1...]] [--rounds N] [--seeds N]

Several regions (";"-separated) are tried in order when a failing net has no pin-fed end to narrow; after the last,
the net's geometry is measured with the RCF oracle (tapforce.py --job, option B; only with --probe: it calls Quartus)
and the regions start again.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
import threading

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # the repo root
OUT = os.path.join(HERE, "out")
sys.path.insert(0, os.path.join(HERE, "nextpnr"))
import islands  # noqa: E402

NPNR = os.environ.get("NEXTPNR_BIN", os.path.join(HERE, "..", "nextpnr", "build", "nextpnr-himbaechel"))   # the binary (issue #18)


# Deterministic stops (C7): both routers give up after a fixed amount of work (nextpnr/route-caps.patch), not after a
# wall-clock time, so a result never depends on the machine's load.  Successful routes need at most 139 router2
# iterations and 321 router1 arc routes (~360 routes of 2026-12-09); a router1 attempt that churns ran to tens of
# thousands (rd410: 36,000 in 60 s).  Router1's cap was 5000 until 2026-12-31: at a ROM's address inputs an arc takes 0.3 s, so the
# 900 s safety timeout always came first and the design never got a second seed (#106: 8 of 12 such ROMs certify with 600).
R2_MAX_ITER = int(os.environ.get("C10LP_R2_MAXITER", "1000"))
# The first attempt at each connection counts too, so the cap grows with the design: with 600 alone, one of more than 600 connections (the
# UART: 765, SERV: 3,401) could never finish on router1.
R1_MAX_ARCS = int(os.environ.get("C10LP_R1_MAXARCS", "600"))
R1_ARCS_EACH = 3


def connections(netlist: dict) -> int:
    """the input bits that aren't constants"""
    return sum(1 for m in netlist.get("modules", {}).values() for c in m.get("cells", {}).values() for p, bits in c.get("connections", {}).items()
               if c["port_directions"].get(p) == "input" for b in bits if not isinstance(b, str))


def r1_cap(netlist: dict) -> int:
    """router1's cap for a design: three routes per connection, at least R1_MAX_ARCS."""
    return max(R1_MAX_ARCS, R1_ARCS_EACH * connections(netlist))


# In a design of more connections than this router2 gets the seeds and router1 none: on SERV (3,800) router1 had 2,000 left after 11,000
# routes, router2 finished each of five placements within 40 iterations (#96); the UART's boxes were all routed by router2 too.
LARGE = int(os.environ.get("C10LP_LARGE", "600"))
# #115: leave LABs empty that have fewer than this many of their ~38 input lines within reach over certified PIPs (26: 35 LABs on 2 January 2027); 0: off
POOR = int(os.environ.get("C10LP_POOR", "0"))


CAPS = [*os.environ.get("C10LP_NPNR_ARGS", "").split(), "--router2-max-iter", str(R2_MAX_ITER), "--router1-max-arcs", str(R1_MAX_ARCS)]      # route() sets router1's for the design


R2_SEEDS = 4                                              # router2 seeds per round, independent of NPNR_PAR (#10)


def run(cmd, log, env, timeout=900, caps=None):
    """One nextpnr run.  The timeout is only a safety net (the caps stop a run within seconds); if it ever fires the
    result depended on the clock, so it is reported loudly."""
    with open(log, "w") as f:
        try:
            return subprocess.run(cmd + (caps or CAPS), stdout=f, stderr=subprocess.STDOUT, timeout=timeout, env=env).returncode
        except subprocess.TimeoutExpired:
            # a result that depends on the machine's speed is not used (issue #10: it returned 124 like a failed seed,
            # and the warning went to stderr, which design.py doesn't show)
            raise SystemExit(f"round: nextpnr hit the {timeout} s safety timeout ({os.path.basename(log)}): the result "
                             f"would depend on the machine's speed; stopping")


# A route that misses the 100 MHz target is complete and correct, only slower.  The target is there to keep nets short; the clock is
# 48 MHz, and Quartus's timing check (ycheck.py --timing) judges against that.  nextpnr's delays are nominal, so with a margin:
SLOW_OK = float(os.environ.get("C10LP_SLOW_OK", "60"))   # MHz, nextpnr's own estimate; 0: only routes that meet the target


def fmax(text: str) -> float | None:
    """The estimate of the slowest clock after routing, from nextpnr's log (the last one it prints for each clock)."""
    last = {m[1]: float(m[2]) for m in re.finditer(r"Max frequency for clock\s+'([^']+)':\s+([\d.]+) MHz", text)}
    return min(last.values()) if last else None


def binary() -> str:
    """The first 16 digits of the nextpnr binary's sha256: `make strict-db` copies build/ over build-strict/, so a patched binary put only
    in the latter was silently replaced (31 Dec: runs described as patched weren't, and a placer hang came back)."""
    try:
        with open(NPNR, "rb") as f:
            return hashlib.file_digest(f, "sha256").hexdigest()[:16]
    except OSError:
        return "?"


def main() -> int:
    """route(); if it finds nothing that meets the target, the fastest complete route it saw (#96: the UART in three small boxes)."""
    slow = {}
    print(f"nextpnr binary: {binary()}", flush=True)
    rc = route(slow)
    if rc and slow.get("mhz", 0) >= SLOW_OK > 0:
        print(f"round {slow['round']}: routed with {slow['how']}, slower than the target: {slow['mhz']:.0f} MHz by nextpnr's estimate", flush=True)
        os.replace(slow["file"], slow["routed"])
        return subprocess.run([sys.executable, os.path.join(HERE, "nextpnr", "npnr2asm.py"), slow["routed"], *slow["args"]]).returncode
    if slow.get("file") and os.path.exists(slow["file"]):
        os.remove(slow["file"])
    return rc


def route(slow: dict) -> int:
    args = sys.argv[1:]
    opt = lambda k, d: args[args.index(k) + 1] if k in args else d
    netlist, side, top = [a for i, a in enumerate(args) if not a.startswith("--") and
                          (i == 0 or not args[i - 1].startswith("--"))][:3]
    rounds, seeds = int(opt("--rounds", 6)), int(opt("--seeds", 20))
    all_regions = opt("--region", "3,3,9,9").split(";")
    regions_list = list(all_regions)
    region = regions_list.pop(0)
    probed, widened = {}, {}
    regions_path = netlist.replace(".json", "_regions.json")
    regions = json.load(open(regions_path))
    size = json.load(open(netlist))
    CAPS[-1] = str(r1_cap(size))
    large = connections(size) > LARGE
    first = os.environ.get("C10LP_ROUTER", "router2" if large else "router1")
    work = os.path.join(OUT, f"npnr_{top}_io_regions.json")
    routed, log = os.path.join(OUT, f"npnr_{top}_routed.json"), os.path.join(OUT, f"npnr_{top}.log")
    env = dict(os.environ, C10LP_REGION=region, C10LP_CELL_REGIONS=work)
    if POOR and os.environ.get("C10LP_STRICT") == "1":
        env["C10LP_POOR_LABS"] = ";".join(f"{x},{y}" for x, y in sorted(islands.few(POOR)))
    # a real timing target (the default 12 MHz makes detours free: cnt_sclr's routes wandered from X6 to X30, through
    # many rarely used hops); timing-driven placement and routing then keep nets short
    lock = threading.Lock()
    base = [NPNR, "--device", "10CL016", "--json", netlist, "--pre-place", os.path.join(HERE, "nextpnr", "region_row.py"),
            "--freq", opt("--freq", "100")]

    def routes(seed: int, router: str, out: str, lg: str, caps=None) -> int:
        """One nextpnr run; 0 if it routed and met the target.  A complete route that only misses the target: 1, remembered if it is
        the fastest so far."""
        rc = run(base + ["--seed", str(seed), "--router", router, "--timing-allow-fail", "--write", out], lg, env, **({"caps": caps} if caps else {}))
        if rc or "FAIL at" not in (text := open(lg).read()):
            return rc
        got = {m[1]: m[2] for m in re.finditer(r"Max frequency for clock\s+'([^']+)':\s+[\d.]+ MHz \((PASS|FAIL)", text)}
        if "FAIL" not in got.values():
            return 0                                     # only the estimate before routing missed it
        with lock:
            rank = (mhz := fmax(text) or 0, -rnd, router != "router2", -seed)      # equal speeds: not by which run ended first
            if rank <= slow.get("rank", (0,)):
                os.remove(out)
            else:
                os.replace(out, f"{routed}.slow")
                slow.update(rank=rank, mhz=mhz, round=rnd, how=f"{router}, seed {seed}", file=f"{routed}.slow", routed=routed, args=[side, top])
        return 1
    for rnd in range(rounds):
        json.dump(regions, open(work, "w"))
        net = None
        # seeds in parallel batches (NPNR_PAR, default 4; nextpnr is single-threaded), each with its own output and
        # log; the lowest seed that routes wins, so the result is the same as running them in order
        import concurrent.futures as cf
        par = int(os.environ.get("NPNR_PAR", "4"))
        # C10LP_SEED_EARLY=K (#61; 0 = off, the default): stop the round once the first >= K seeds have all failed
        # naming the same net (a refused design spent ~16 min on 20 seeds churning on one net; a route takes ~2 s)
        early, failed_nets = int(os.environ.get("C10LP_SEED_EARLY", "0")), []
        for b0 in range(1, seeds + 1, par):
            batch = list(range(b0, min(b0 + par, seeds + 1)))
            with cf.ThreadPoolExecutor(len(batch)) as ex:
                rcs = list(ex.map(lambda sd: routes(sd, first, f"{routed}.s{sd}", f"{log}.s{sd}"), batch))
            ok = [sd for sd, rc in zip(batch, rcs) if rc == 0]
            for sd in batch:
                if not ok or sd != ok[0]:
                    mm = re.search(r"Failed to find a route for arc \d+ of net (\S+)\.", open(f"{log}.s{sd}").read())
                    net = mm.group(1) if mm else net
                    failed_nets.append(mm.group(1) if mm else None)
            if ok:
                sd = ok[0]
                os.replace(f"{routed}.s{sd}", routed)
                os.replace(f"{log}.s{sd}", log)
                for x in batch:
                    for f in (f"{routed}.s{x}", f"{log}.s{x}"):
                        if os.path.exists(f):
                            os.remove(f)
                print(f"round {rnd}: routed with seed {sd}", flush=True)
                return subprocess.run([sys.executable, os.path.join(HERE, "nextpnr", "npnr2asm.py"), routed, side,
                                       top]).returncode
            os.replace(f"{log}.s{batch[-1]}", log)          # the last failing run's log, for the checks below
            for x in batch[:-1]:
                if os.path.exists(f"{log}.s{x}"):
                    os.remove(f"{log}.s{x}")
            if early and len(failed_nets) >= early and failed_nets[0] and len(set(failed_nets)) == 1:
                print(f"round {rnd}: the first {len(failed_nets)} seeds all fail on net {failed_nets[0]}: "
                      f"no more seeds (C10LP_SEED_EARLY={early})", flush=True)
                break
        # router2 (negotiated congestion over all nets) on a few seeds before narrowing: router1 often churns to the
        # time limit with 1-3 arcs left (4 of 7 unroutable in the 60-design M6 measurement)
        # a fixed number of seeds (issue #10: it was NPNR_PAR, so the output could depend on a parallelism setting),
        # run NPNR_PAR at a time; the lowest seed that routes wins
        # a large design had router2 on every seed: here it gets router1 on a few, which also names a net that has no way at all (the
        # UART's boxes b4 / b10), so that the steps below can move its cells
        second = "router1" if large and first == "router2" else "router2"
        # that router1 is there for the name: with the floor as its cap, for near the die's edge each route takes long (b4: 900 s with the full cap)
        short = CAPS[:-1] + [str(R1_MAX_ARCS)] if second == "router1" else None
        r2 = [] if large and slow.get("mhz", 0) >= SLOW_OK > 0 else list(range(1, R2_SEEDS + 1))
        rcs = []
        for b0 in range(0, len(r2), par):
            batch = r2[b0:b0 + par]
            with cf.ThreadPoolExecutor(len(batch)) as ex:
                rcs += list(ex.map(lambda sd: routes(sd, second, f"{routed}.r{sd}", f"{log}.r{sd}", short), batch))
        ok = [sd for sd, rc in zip(r2, rcs) if rc == 0]
        for x in r2 if second == "router1" and not ok else []:
            mm = re.search(r"Failed to find a route for arc \d+ of net (\S+)\.", open(f"{log}.r{x}").read())
            net = mm.group(1) if mm else net
        for x in r2:
            if not ok or x != ok[0]:
                for f in (f"{routed}.r{x}", f"{log}.r{x}"):
                    if os.path.exists(f):
                        os.remove(f)
        if ok:
            os.replace(f"{routed}.r{ok[0]}", routed)
            os.replace(f"{log}.r{ok[0]}", log)
            print(f"round {rnd}: routed with {second}, seed {ok[0]}", flush=True)
            return subprocess.run([sys.executable, os.path.join(HERE, "nextpnr", "npnr2asm.py"), routed, side,
                                   top]).returncode
        if large and slow.get("mhz", 0) >= SLOW_OK > 0:
            return 1                                     # a complete route: more rounds would cost minutes each, for speed only
        if net is None:
            # a placement that can't be legalised (tight pin-fed LAB sets under the LAB control rule: rd451 / rd457 /
            # rd459): widen that cell's set by the whole current region and try again
            mp = re.search(r"Unable to find legal placement for cell '([^']+)'", open(log).read())
            own = mp and (mp.group(1)[2:] if mp.group(1).startswith("r_") else mp.group(1))
            if own and own in regions and not widened.get(own):
                x0, y0, x1, y1 = map(int, region.split(","))
                add = [[x, y] for x in range(x0, x1 + 1) for y in range(y0, y1 + 1)]
                regions[own] = regions[own] + [l for l in add if l not in regions[own] and len(l) == 2]
                widened[own] = True
                print(f"round {rnd}: no legal placement for {own}: its LAB set widened to the region {region}", flush=True)
                continue
            if regions_list:
                # router1 / router2 ran out of time with a few arcs left (congestion: 4 of 7 unroutable in the 60-design
                # measurement): a larger region spreads the logic
                region = regions_list.pop(0)
                env["C10LP_REGION"] = region
                print(f"round {rnd}: no route and no net named (congestion): next region {region}", flush=True)
                continue
            print(f"round {rnd}: no seed routes and nextpnr names no net:\n{open(log).read()[-600:]}")
            return 1
        placed = os.path.join(OUT, f"npnr_{top}_placed.json")
        if os.path.exists(placed):                       # an earlier run's placement must not decide this cut (#10)
            os.remove(placed)
        rcp = run(base + ["--seed", str(seeds), "--no-route", "--write", placed], log + ".place", env)
        if rcp != 0 or not os.path.exists(placed):
            # #115: the diagnosis run (the last seed) may not legalise a placement that other seeds found (tight
            # pin-fed LAB sets, as above): a placement failure of this round, widened the same way; the round limit
            # stays the stop (b3 / b6 / b10 of the UART benchmark ended here)
            mp = re.search(r"Unable to find legal placement for cell '([^']+)'", open(log + ".place").read())
            own = mp and (mp.group(1)[2:] if mp.group(1).startswith("r_") else mp.group(1))
            if own and own in regions and not widened.get(own):
                x0, y0, x1, y1 = map(int, region.split(","))
                add = [[x, y] for x in range(x0, x1 + 1) for y in range(y0, y1 + 1)]
                regions[own] = regions[own] + [l for l in add if l not in regions[own] and len(l) == 2]
                widened[own] = True
                print(f"round {rnd}: net {net} fails; the place-only run can't place {own}: its LAB set widened to the "
                      f"region {region}", flush=True)
                continue
            print(f"round {rnd}: the place-only run failed (exit {rcp}):\n{open(log + '.place').read()[-400:]}")
            return 1
        mod = next(iter(json.load(open(placed))["modules"].values()))
        bit = mod["netnames"][net]["bits"][0]
        ends = {name: c["attributes"]["NEXTPNR_BEL"] for name, c in mod["cells"].items()
                if any(bit in bb for bb in c["connections"].values())}
        cut = None
        for name, bel in sorted(ends.items()):
            own = name[2:] if name.startswith("r_") else name
            lab = list(map(int, re.match(r"X(\d+)Y(\d+)/", bel).groups()))
            if own in regions and len(regions[own]) > 1 and lab in regions[own]:
                regions[own].remove(lab)
                cut = (own, lab)
                break
        if cut is None and regions_list:
            region = regions_list.pop(0)
            env["C10LP_REGION"] = region
            print(f"round {rnd}: net {net} fails, no pin-fed end to narrow: next region {region}", flush=True)
            continue
        if cut is None and not probed.get(net) and "--probe" in args:
            # option B: measure the failing net's geometry with the RCF oracle (tapforce.py --job, as npnr_flow.py),
            # rebuild the switch table and the database, and start again from the first region
            lab = lambda b: tuple(map(int, re.match(r"X(\d+)Y(\d+)/", b).groups()))
            src = next((b for nm, b in ends.items() if mod["cells"][nm]["connections"].get("Q", [None])[0] == bit
                        or mod["cells"][nm]["connections"].get("F", [None])[0] == bit), None)
            # (not in strict mode, goal C: the strict database holds measured switches only; probing would rebuild
            # the normal one)
            if src and re.search(r"/LE(\d+)_", src) and os.environ.get("C10LP_STRICT") != "1":
                slot = 2 * int(re.search(r"/LE(\d+)_", src).group(1))
                sx, sy = lab(src)
                import random
                found = [sd for sd in range(5000 + 1000 * rnd, 6000 + 1000 * rnd)
                         if slot in random.Random(sd).sample(range(0, 32, 2), 8)][:2]
                sinks = sorted({lab(b) for b in ends.values() if lab(b) != (sx, sy) and "/LE" in b})
                print(f"round {rnd}: net {net} from X{sx}Y{sy} N{slot} to {sinks}: probing (seeds {found})", flush=True)
                for tx, ty in sinks:
                    for sd in found:
                        subprocess.run([sys.executable, os.path.join(HERE, "mapping", "tapforce.py"), "--job",
                                        f"{sx},{sy},{tx - sx},{ty - sy},{sd}"])
                subprocess.run([sys.executable, os.path.join(HERE, "lib", "switchmodel.py"), "build"],
                               stdout=subprocess.DEVNULL)
                subprocess.run([os.path.join(HERE, "nextpnr", "build_chipdb.sh")], stdout=subprocess.DEVNULL)
                probed[net] = True
                region = all_regions[0]
                regions_list = list(all_regions[1:])
                env["C10LP_REGION"] = region
                continue
        if cut is None:
            print(f"round {rnd}: net {net} fails and no pin-fed end has another LAB to go to ({ends})")
            return 1
        print(f"round {rnd}: net {net} fails; {cut[0]} leaves X{cut[1][0]}Y{cut[1][1]} "
              f"({len(regions[cut[0]])} LABs left)", flush=True)
    print(f"no routing after {rounds} rounds")
    return 1


if __name__ == "__main__":
    sys.exit(main())
