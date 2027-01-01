#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Goal C validation (R6; criteria C2, C4, C5): fresh random designs through the strict flow, each certificate
checked twice more.

Per design (mapping/designcheck.py's generator: 3-8 registers, random logic of D1..D4 and the registers, sometimes a
clock enable from a pin): `make design STRICT=1 NOCHECK=1` in the best-scoring regions (mapping/regionscore.py) until
it certifies; for a certified file the flow's own independent check (decode every bit, decompile, prove equivalent:
flow/sdecode.py, flow/snetlist.py) and then the Quartus cross-check (flow/ycheck.py: Quartus with our placement and
routing forced must give the same file except the RCF-mode bit).  A certified file that isn't bit-identical is a
false certificate (C4 allows none).
Each finished design's intermediates move to out/sv/<batch>/ (stash()).
Output: out/strictval.json {design: {...}} and a summary: certified share (C2), equivalence (C5), false
certificates (C4).

  [SV_MAXREG=37] strictval.py [N] [SEED0] [--jobs J] [--regions K]      (J designs in parallel, default 3; K regions tried, default 6)
  strictval.py --summary
"""
import json
import os
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("mapping", "lib", "flow")]
OUT = os.path.join(HERE, "out")
K = 6
# one region attempt at most this long (SV_REGION_TIMEOUT, s): a successful one takes ~16 s, but a nearly routable
# design ran up to 12 rounds x 20 nextpnr seeds per region (was 2400 s: hours per design over 6 regions)
REGION_TIMEOUT = int(os.environ.get("SV_REGION_TIMEOUT", "900"))
DESIGN_BUDGET = int(os.environ.get("SV_DESIGN_BUDGET", "1200"))   # all region attempts of one design together
RES = os.environ.get("SV_RES", os.path.join(OUT, "strictval.json"))



def refusal_cause(txt: str, top: str) -> str:
    """Why one region's attempt didn't certify (Kepler's nit on #95, 2026-12-28: recountable from the record, not from
    router logs): the flow's output plus nextpnr's own log for the design, classified by the tools' own messages."""
    log = txt
    lp = os.path.join(OUT, f"npnr_{top}.log")
    if os.path.exists(lp):
        try:
            log += "\n" + open(lp, errors="replace").read()
        except OSError:
            pass
    if "certified by construction" in txt and "STRICT: REFUSED" not in txt:
        return "certified"
    if "STRICT: REFUSED" in txt:
        return "refused by the independent check"
    if "FAILED: timeout" in txt:
        return "timeout"
    if "Unable to find legal placement" in log:
        return "placement"
    if "gave up after" in log:
        return "routing: congestion"
    if "Failed to find a route for arc" in log:
        return "routing: no path"
    if "Routing design failed" in log:
        return "routing: other"
    m = re.search(r"^(?:ERROR|STOP|FAILED)[: ].*$", log, re.M)
    return "other: " + (m[0][:120] if m else "no error line")


def longest_chain(top: str) -> int | None:
    """The longest carry chain in the design, in cells (Kepler on #74, 2026-12-29: chain-length limits must follow the
    records): from nextpnr's input netlist (out/npnr_TOP.json), following each LE's COUT to the cell whose carry-in
    input it feeds. None if the netlist is missing."""
    p = os.path.join(OUT, f"npnr_{top}.json")
    if not os.path.exists(p):
        return None
    m = next(iter(json.load(open(p))["modules"].values()))
    cout = {b: n for n, c in m["cells"].items() for b in c["connections"].get("COUT", [])}
    nxt = {}
    for n, c in m["cells"].items():
        for port, bits in c["connections"].items():
            if port in ("CIN", "I[2]", "I[3]"):
                for b in bits:
                    if b in cout and cout[b] != n:
                        nxt[cout[b]] = n
    best = 0
    for h in set(nxt) - set(nxt.values()):
        k, x = 1, h
        while x in nxt and k <= len(nxt):
            x, k = nxt[x], k + 1
        best = max(best, k)
    return best


def used_switches(top: str) -> dict | None:
    """The switches the certified file uses, from its decode (out/decoded_TOP.pkl, flow/design.py), each with what
    certified it (certify.Strict.status) and its goal-C class key or goal-D solved key where it has one (issue #5: which
    codes the validation record exercised)."""
    import pickle
    p = os.path.join(OUT, f"decoded_{top}.pkl")
    if not os.path.exists(p):
        return None
    sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping") if os.path.join(HERE, d) not in sys.path]
    import certify
    import classsolve as CS
    import muxanalyse as MA
    import switchmodel as S
    global _ST
    if "_ST" not in globals():
        _ST = certify.Strict(S.Model())
    r = pickle.load(open(p, "rb"))["result"]
    out = {}
    for u, v in r["switches"]:
        if not (isinstance(u, str) and isinstance(v, str)):
            if isinstance(u, tuple) and u and u[0] in ("ctlmux", "ctlport"):
                # LAB control: the mux slot in use (slot 2: clock enable / sync clear, 0: async clear; issue #4)
                out.setdefault("_control", []).append("|".join(map(str, u)))
            continue                                     # other rule entries (LUTs, LE use)
        ck, _lab, _t = _ST.class_key(u, v)
        dk = CS.key_of(u, v, _ST.anc, MA)
        out[f"{u}->{v}"] = {"status": _ST.status(u, v), "class key": ck, "solved key": "|".join(map(str, dk)) if dk else None}
    return out


_RCF = re.compile(r"\s*(?:(label|branch_point) = )?(?:Label_)?(\w+):X(\d+)Y(\d+)S(\d+)I(\d+)\b")


def rcf_switches(text: str) -> set:
    """The switches of a routing constraint file: each signal's wires in order (labelled, or bare on the way to an
    output pin), a branch point naming the wire a new branch starts from."""
    out, at = set(), None
    for ln in text.splitlines():
        if ln.lstrip().startswith(("signal_name", "dest")):          # a branch ends at its destination
            at = None
        m = _RCF.match(ln)
        if m:
            n = f"{m[2]}_X{m[3]}_Y{m[4]}_N{m[5]}_I{m[6]}"
            if m[1] != "branch_point" and at:
                out.add(f"{at}->{n}")
            at = n
    return out


def routed_switches(top: str) -> list | None:
    """The switches the router used, from the design's own route: the .rcf forced on Quartus in the cross-check, whose
    honoured branches are the evidence (Kepler, #74 comment 8239410722: a decoded file can name a switch nobody used)."""
    fs = [f for f in (os.path.join(batch_dir(), f"ypnr_{top}.rcf"), os.path.join(OUT, f"ypnr_{top}.rcf")) if os.path.exists(f)]
    return sorted(rcf_switches(open(fs[0]).read())) if fs else None


def used_pins(src: str) -> set:
    """The input pins (A..D) a design reads, outside its module header."""
    body = src.split(");", 1)[1] if ");" in src else src
    return {p for p in "ABCD" if re.search(r"\b" + p + r"\b", body)}


def pick(regions: list, pins: set, k: int, big: int = 2, nreg: int = 0) -> list:
    """The k best-scoring small regions (up to 3 x 2 LABs) whose certifiable pin paths cover the pins the design uses,
    then the `big` best bigger ones (3 x 3, 4 x 3, 3 x 4): ranked by share alone those never came up, yet they
    certified 15 of 48 designs the small ones refused (2026-12-07)."""
    def size(r):
        x0, y0, x1, y1 = map(int, r["box"].split(","))
        return (x1 - x0 + 1) * (y1 - y0 + 1)
    ok = [r for r in regions if pins <= set(r.get("pins", "ABCD"))]
    small, bigs = [r["box"] for r in ok if size(r) <= 6][:k], [r["box"] for r in ok if size(r) > 6][:big]
    # designs with more than 15 registers never certified in a small box (big2a: 1 / 88): big boxes first
    # SV_AREA: the measured area for connectivity-aware placement (C10LP_STRICTPLACE=1, nextpnr/strictplace.py): first
    # for designs above 15 registers (rd32044, 36 registers: certified there and bit-identical, 2026-12-08)
    area = [os.environ["SV_AREA"]] if os.environ.get("SV_AREA") else []
    # (first for every design: tried last, designs of 10-15 registers ran out of their budget before reaching it)
    # (not the area alone for designs above 15 registers: tried 2026-12-08, same 60 designs: 38 certified against 43 with
    # the other boxes after the area; 5 certified only in a big box)
    return area + (bigs + small if nreg > 15 else small + bigs)


def batch_dir(res: str = None) -> str:
    """out/sv/<batch>/ for a results file out/strictval_<batch>.json (out/sv/default/ for out/strictval.json)."""
    b = os.path.basename(res or RES)[:-5].replace("strictval", "").lstrip("_") or "default"
    return os.path.join(OUT, "sv", b)


def stash(top: str, res: str = None) -> int:
    """Move a finished design's intermediates (out/<top>.v / .json, npnr_<top>*, ypnr_<top>*, decoded_<top>.v, ...) into
    out/sv/<batch>/, so out/ doesn't fill with them (120,000 files slowed every listing).  For a recheck, copy them
    back to out/."""
    import glob
    import shutil
    d = batch_dir(res)
    os.makedirs(d, exist_ok=True)
    n = 0
    for f in glob.glob(os.path.join(OUT, f"*{top}.*")) + glob.glob(os.path.join(OUT, f"*{top}_*")):
        b = os.path.basename(f)
        if re.fullmatch(rf"(npnr_|ypnr_|decoded_)?{top}([._].*)?", b) and os.path.isfile(f):
            shutil.move(f, os.path.join(d, b))
            n += 1
    return n


def one(seed: int, regions: list) -> dict:
    import time
    t0 = time.time()
    rec = _one(seed, regions)
    rec["seconds"] = round(time.time() - t0)
    stash(f"rd{seed}")
    return rec


def _one(seed: int, regions: list) -> dict:
    import designcheck as DC
    # SV_MAXREG > 8: the bigger class (10..SV_MAXREG registers; C2's 70% target for 10-37)
    # SV_ENA=1: every design with a clock enable (issue #4; with SV_NOENA=0 the enables can't become logic)
    mx = int(os.environ.get("SV_MAXREG", "8"))
    if os.environ.get("SV_GEN") == "3":                  # issue #47's pattern on purpose (designcheck.design3)
        return run_design(f"rd{seed}", DC.design3(seed), regions)
    if os.environ.get("SV_GEN") == "4":                  # F1 (#98): arithmetic (designcheck.design4; with C10LP_CARRY=1)
        return run_design(f"rd{seed}", DC.design4(seed), regions)
    if os.environ.get("SV_GEN") == "5":                  # #100: sums read by logic, as in real designs (designcheck.design5)
        return run_design(f"rd{seed}", DC.design5(seed), regions)
    if os.environ.get("SV_GEN") == "2":                  # the broader generator (issue #3)
        return run_design(f"rd{seed}", DC.design2(seed, mx), regions)
    return run_design(f"rd{seed}", DC.design(seed, mx, os.environ.get("SV_ENA") == "1"), regions)


def run_design(top: str, src: str, regions: list) -> dict:
    """Any design (Verilog source, module `top`): strict build over the picked regions, then Quartus's cross-check of
    a certified file (also used by mapping/c3set.py, the C3 composition test set)."""
    v = os.path.join(OUT, f"{top}.v")
    open(v, "w").write(src)
    # SV_GRID: every box is "big" (8 x 6 = 48 LABs), so pick's cap of 2 big boxes made --regions K a no-op: the D2
    # batches tried 2 boxes per design (2026-12-26); there, up to K boxes
    regions = pick(regions, used_pins(src), K, big=K if os.environ.get("SV_GRID") or os.environ.get("SV_BOXES") else 2,
                   nreg=len(re.findall(r"always @", src)))
    # #87 (Kepler on #80): SV_PIN_LES=FILE (a JSON list of [x, y, N]): design rd<s> pins one LE to entry s % len
    # (C10LP_PIN_LE, c10lp_netlist.py) and is tried only in the 8 x 6 box around it, so a plane-boundary LE's cells are
    # compared with Quartus there; the record says which LE and whether the build used it
    pin_le = None
    if os.environ.get("SV_PIN_LES"):
        les_ = json.load(open(os.environ["SV_PIN_LES"]))
        pin_le = les_[int(re.sub(r"\D", "", top)) % len(les_)]
        bx0 = min(max(1, pin_le[0] - 3), 33); by0 = min(max(1, pin_le[1] - 2), 23)
        regions = [f"{bx0},{by0},{bx0 + 7},{by0 + 5}"]
    import time as _time
    t_start = _time.time()
    rec = {"tried": []}
    # a design with a clock enable: in the measured area, also with the enables as logic (C10LP_NO_ENA, design.py),
    # right after the normal attempt there (SV_NOENA=0 turns it off)
    noena = os.environ.get("SV_NOENA", "1") == "1" and re.search(r"if \(", src) is not None
    att = [(r, False) for r in regions]
    if noena and os.environ.get("SV_AREA") in regions:
        i = regions.index(os.environ["SV_AREA"])
        att.insert(i + 1, (os.environ["SV_AREA"], True))
    for r, ne in att:
        # a time budget per design (SV_DESIGN_BUDGET, s): refused designs took 97% of a bigger-design batch's time
        left = DESIGN_BUDGET - (_time.time() - t_start)
        if left <= 30:
            rec["budget"] = True                         # stopped by the budget: counted as refused (and no
            rec["certified"] = False                     # cross-check: there is no certified file; the break skipped
            return rec                                   # the loop's else and crashed the result loop, 2026-12-07)
        env = dict(os.environ, C10LP_REGIONS=r, NPNR_PAR=os.environ.get("NPNR_PAR", "2"))
        if pin_le:
            env["C10LP_PIN_LE"] = ",".join(map(str, pin_le))
        if ne:
            env["C10LP_NO_ENA"] = "1"
        if os.environ.get("SV_AREA") == r and os.environ.get("SV_BIG_SEEDS"):
            env["C10LP_SP_SEEDS"] = os.environ["SV_BIG_SEEDS"]   # placer seeds in the area (design.py)
        # its own process group, killed whole on timeout (a plain timeout killed make only; nextpnr kept running)
        import signal
        p = subprocess.Popen(["make", "design", f"V={v}", f"TOP={top}", "STRICT=1", "NOCHECK=1"], cwd=HERE, env=env,
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, start_new_session=True)
        try:
            txt = p.communicate(timeout=min(REGION_TIMEOUT, left))[0]
        except subprocess.TimeoutExpired:
            os.killpg(p.pid, signal.SIGKILL)
            p.communicate()
            txt = "FAILED: timeout"
        rec["tried"].append(r + (" noena" if ne else ""))
        rec.setdefault("causes", []).append(refusal_cause(txt, top))
        if "certified by construction" in txt and "STRICT: REFUSED" in txt:
            # certified, then refused by the flow's own independent check (decode / decompile / proof): no file was
            # produced, so not a certified design (2026-12-13, rd84073: two cells not as written, not equivalent)
            rec["tried"][-1] += " refused by the independent check"
            rec.setdefault("refused_after_certificate", []).append(
                {"region": r, "why": next((l for l in txt.splitlines() if l.startswith("STRICT: REFUSED")), "")[:300],
                 "decode": next((l for l in txt.splitlines() if l.startswith("decode:")), "")[:300]})
            continue
        if "certified by construction" in txt:
            rec["region"] = r
            rec["noena"] = ne
            rec["certified"] = True
            rec["decode"] = next((l for l in txt.splitlines() if l.startswith("decode:")), "")
            rec["source"] = "proven" if "decompile: SOURCE EQUIVALENT" in txt else None     # (without that proof: refused since 2026-12-31, #113)
            rec["equivalent"] = "EQUIVALENT (" in next((l for l in txt.splitlines() if l.startswith("decompile:")), "")
            # provenance (review V4): the tables' fingerprint design.py printed, and the commit
            tb = re.search(r"tables: (\w+)", txt)
            rec["tables"] = tb[1] if tb else None
            st = re.search(r"^settings: (\{.*\})$", txt, re.M)           # the settings in force (issue #17)
            rec["settings"] = json.loads(st[1]) if st else None
            rec["commit"] = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=HERE, capture_output=True,
                                           text=True).stdout.strip()
            # whether tracked files differed from that commit (issue #6: a record made on modified code looked like one
            # made at the commit); the changed paths are kept so the record says what differed
            changed = subprocess.run(["git", "status", "--porcelain", "--untracked-files=no"], cwd=HERE,
                                     capture_output=True, text=True).stdout.split("\n")
            rec["dirty"] = [ln[3:] for ln in changed if ln.strip()]
            rec["switches"] = used_switches(top)            # issue #5: which switches / class keys the design used
            rec["routed switches"] = routed_switches(top)   # ... and the router's own list (Kepler, #74)
            rec["longest_chain"] = longest_chain(top)      # F1 (#98, #74): the longest carry chain, in cells
            break
    else:
        rec["certified"] = False
        return rec
    # the Quartus cross-check of the certified file
    # (timing analysis only with SV_TIMING=1: C4 asks for bit-identity, and quartus_sta was ~20-30% of the check)
    tim = ["--timing"] if os.environ.get("SV_TIMING") == "1" else []
    try:
        p = subprocess.run([sys.executable, "flow/ycheck.py", f"out/{top}.json", top, *tim, "--fresh"], cwd=HERE,
                           capture_output=True, text=True, timeout=3600)
        t, rc_, err_ = p.stdout, p.returncode, p.stderr[-300:]
    except subprocess.TimeoutExpired:                    # review V5: a timeout aborted the batch
        t, rc_, err_ = "", None, "ycheck timed out (3600 s)"
    rec["xcheck_rc"], rec["xcheck_stderr"] = rc_, err_    # review V5: kept, not dropped
    m = re.search(r"branches honoured (\d+) / (\d+)", t)
    d = re.search(r"core bits differing (\d+)", t)
    per = re.search(r"periphery bytes differing: (\d+)", t)
    rec["xcheck"] = {"honoured": m and [int(m[1]), int(m[2])], "core_differing": d and int(d[1]),
                     "periphery": per and int(per[1]), "timing": ("PASS" if "timing: PASS" in t else "FAIL?") if tim else "not run"}
    import ycheck as _Y
    identical = (m and m[1] == m[2]) and d and _Y.only_rcf_bit(t) and (per and int(per[1]) == 0)
    rec["identical"] = bool(identical)
    if pin_le:
        rec["pin_le"] = pin_le
        fa = os.path.join(batch_dir(), f"ypnr_{top}.fasm")
        fa = fa if os.path.exists(fa) else os.path.join(OUT, f"ypnr_{top}.fasm")
        rec["pin_le_used"] = os.path.exists(fa) and any(
            l.startswith(f"LAB_X{pin_le[0]}_Y{pin_le[1]}.LE{pin_le[2]}.LUT.INIT") for l in open(fa))
    if not (m and d and per):
        # the cross-check didn't run (Quartus rejected its input: rd45093, an invalid net name): unverified, not false
        rec["unverified"] = True
        rec["false_certificate"] = False
        rec["xcheck_error"] = t[-300:]
    else:
        rec["false_certificate"] = not identical
    return rec


def summary(res: dict) -> str:
    n = len(res)
    cert = [k for k, v in res.items() if v.get("certified")]
    eq = [k for k in cert if res[k].get("equivalent")]
    ident = [k for k in cert if res[k].get("identical")]
    false = [k for k in cert if res[k].get("false_certificate")]
    unver = [k for k in cert if res[k].get("unverified")]
    return (f"{n} fresh designs: {len(cert)} certified ({100 * len(cert) // max(n, 1)}%, C2); decompiled and proven "
            f"equivalent {len(eq)}/{len(cert)} (C5); Quartus cross-check bit-identical {len(ident)}/{len(cert)}; "
            f"false certificates {len(false)} (C4){': ' + ', '.join(false) if false else ''}"
            + (f"; NOT VERIFIED (Quartus build failed; neither identical nor false) {len(unver)}: {', '.join(unver)}"
               if unver else ""))


def main() -> int:
    a = sys.argv[1:]
    res = json.load(open(RES)) if os.path.exists(RES) else {}
    if "--summary" in a:
        print(summary(res))
        return 0
    jobs = int(a[a.index("--jobs") + 1]) if "--jobs" in a else 3
    k = int(a[a.index("--regions") + 1]) if "--regions" in a else 6
    a = [x for i, x in enumerate(a) if not x.startswith("--") and (i == 0 or not a[i - 1].startswith("--"))]
    n, seed0 = (int(a[0]) if a else 20), (int(a[1]) if len(a) > 1 else 5000)
    global K
    K = k
    rs_ = "regionscore_goald.json" if os.environ.get("C10LP_GOALD") == "1" else "regionscore.json"   # goal D: its own
    regions = json.load(open(os.path.join(OUT, rs_)))
    if os.environ.get("SV_BOXES"):
        # #74: exactly these boxes ("x0,y0,x1,y1;..."), whatever their score or number of LABs (SV_GRID starts at row 1 and
        # leaves out boxes less than half full, so it can't reach X1-8 of row 20, next to the hole)
        if os.environ.get("SV_GRID") or os.environ.get("SV_REGIONS"):
            raise SystemExit("SV_BOXES: not together with SV_GRID or SV_REGIONS")
        import basegen as _B
        labs_ = {(x_, y_) for (x_, y_), _f, _l in _B.labs()}
        regions = []
        for b in os.environ["SV_BOXES"].split(";"):
            x0_, y0_, x1_, y1_ = map(int, b.split(","))
            if not any(x0_ <= x_ <= x1_ and y0_ <= y_ <= y1_ for x_, y_ in labs_):
                raise SystemExit(f"SV_BOXES: no LAB in {b}")
            regions.append({"box": f"{x0_},{y0_},{x1_},{y1_}", "pins": "ABCD"})
        print(f"SV_BOXES: {len(regions)} boxes", flush=True)
    elif os.environ.get("SV_GRID"):
        # #53: boxes of W x H LABs tiling the whole die (every box with LABs in it), in a fixed spread order; pair with
        # C10LP_OUT_REGION (the output LE's box, e.g. the whole die) so the logic can sit far from the output pin
        import basegen as _B
        labs_ = {(x_, y_) for (x_, y_), _f, _l in _B.labs()}
        w_, h_ = map(int, os.environ["SV_GRID"].split(","))
        x_start = int(os.environ.get("SV_GRID_X", "1,0").split(",")[0]) if os.environ.get("SV_GRID_X") else 1
        regions = [{"box": f"{x_},{y_},{x_ + w_ - 1},{y_ + h_ - 1}", "pins": "ABCD"}
                   for y_ in range(1, 29, h_) for x_ in range(x_start, 41, w_)
                   if sum((xx, yy) in labs_ for xx in range(x_, x_ + w_) for yy in range(y_, y_ + h_)) >= w_ * h_ // 2]
        if os.environ.get("SV_GRID_X"):                 # only boxes overlapping these columns ("x0,x1"), e.g. a boundary
            gx0, gx1 = map(int, os.environ["SV_GRID_X"].split(","))
            regions = [r for r in regions if int(r["box"].split(",")[0]) <= gx1 and int(r["box"].split(",")[2]) >= gx0]
        if os.environ.get("SV_GRID_Y"):                 # only boxes starting in these rows ("y0,y1"), e.g. the bottom ones
            gy0, gy1 = map(int, os.environ["SV_GRID_Y"].split(","))
            regions = [r for r in regions if gy0 <= int(r["box"].split(",")[1]) <= gy1]
        if os.environ.get("SV_RIM") == "x":
            # only the boxes touching the left or right edge (r3-300: the top / bottom interior boxes gave little)
            regions = [r for r in regions if int(r["box"].split(",")[0]) <= 2 or int(r["box"].split(",")[2]) >= 37]
        if os.environ.get("SV_RIM") == "1":
            # #102 evidence runs: only boxes touching the die's rim (lib/rim.py: X <= 2, X >= 37, Y1, Y28), so the
            # designs' routes use rim switches (r3-296 over the whole die: 89 rim switches in 600 identical designs)
            def _touch(b):
                x0_, y0_, x1_, y1_ = map(int, b.split(","))
                return x0_ <= 2 or x1_ >= 37 or y0_ <= 1 or y1_ >= 28
            regions = [r for r in regions if _touch(r["box"])]
        print(f"SV_GRID: {len(regions)} boxes of {w_} x {h_} LABs over the die", flush=True)
    elif os.environ.get("SV_REGIONS"):
        # issue #5: only these boxes ("x0,y0,x1,y1;..."), in this order (e.g. outside the measured area)
        want = os.environ["SV_REGIONS"].split(";")
        regions = sorted((r for r in regions if r["box"] in want), key=lambda r: want.index(r["box"]))
        missing = set(want) - {r["box"] for r in regions}
        if missing:
            raise SystemExit(f"SV_REGIONS: not in out/{rs_}: {sorted(missing)}")
    seeds = [s for s in range(seed0, seed0 + n) if f"rd{s}" not in res]
    from concurrent.futures import as_completed
    with ThreadPoolExecutor(jobs) as ex:
        # results saved and printed as each design finishes (ex.map returned them in seed order: one slow design
        # held back every later result)
        # SV_SPREAD=1: each design starts at a different point of the region list (spread over the die)
        rot = (lambda s_: regions[(s_ * 7) % len(regions):] + regions[:(s_ * 7) % len(regions)]) \
            if os.environ.get("SV_SPREAD") == "1" and regions else (lambda s_: regions)
        futs = {ex.submit(one, s_, rot(s_)): s_ for s_ in seeds}
        for fu in as_completed(futs):
            s, rec = futs[fu], fu.result()
            res[f"rd{s}"] = rec
            json.dump(res, open(RES + ".tmp", "w"), indent=0)
            os.replace(RES + ".tmp", RES)
            x = rec.get("xcheck", {})
            print(f"rd{s}: " + (f"certified in {rec['region']}, equivalent {rec['equivalent']}, cross-check "
                                f"{'IDENTICAL' if rec['identical'] else ('NOT VERIFIED (Quartus build failed)' if rec.get('unverified') else 'DIFFERENT ' + str(x))}" if rec.get("certified")
                                else f"not certified ({len(rec['tried'])} regions{', budget' if rec.get('budget') else ''})") + f", {rec['seconds']} s", flush=True)
    print(summary(res))
    return 0


if __name__ == "__main__":
    sys.exit(main())
