#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#65 step 2 (Kepler's nit on #65): enumerate what each I/O block's input (IO_DATAIN) can drive, by forcing it.

r3-201 / r3-202 (mapping/edgeio.py) let Quartus route freely and saw which wire each IO_DATAIN drove first: a sample.
Here every candidate is forced: one fz design per probe with input D moved to the pad's pin (xdev pin set
"vidor+D-PIN_x"), D's route forced along its base route up to IO_DATAIN, then the candidate wire, then a continuation the
switch model finds to a LUT input (forcemeasure.continuations).  Quartus honours the route (the switch IO_DATAIN ->
wire exists) or refuses it.  Candidates: every (kind, index, dx, dy) relative to the I/O tile that any IO_DATAIN with
the same side and slot drove in r3-201 / r3-202, applied to each pad.  Builds are only compiled, never loaded.

  iomux.py --plan [--pads N]                -> the probe list and its size, no builds
  iomux.py [--pads N] [--jobs J] [--only PIN] [--part K/N] [--exhaustive | --targeted | --wires FILE [--radius R]] [--skip F] [--out F]   -> out/iomux.json {"PIN|IO_DATAIN->wire": {honoured, message}}
"""
from __future__ import annotations

import concurrent.futures as cf
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping")]
OUT = os.path.join(HERE, "out")
NODE = re.compile(r"(\w+?)_X(\d+)_Y(\d+)_N(\d+)_I(\d+)$")
EXHAUSTIVE = "--exhaustive" in sys.argv
TARGETED = "--targeted" in sys.argv
WIRES = json.load(open(sys.argv[sys.argv.index("--wires") + 1])) if "--wires" in sys.argv else []
WIRES_R = int(sys.argv[sys.argv.index("--radius") + 1]) if "--radius" in sys.argv else 6
UNSUP = sorted({h.split("->")[0] for h in json.load(open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                "out", "d1_unsupported.json")))["switches"]}) if TARGETED else []


def side(x: int, y: int) -> str:
    return "W" if x == 0 else "E" if x >= 41 else "S" if y == 0 else "N"


def observations():
    """{pin: IO_DATAIN node} and {(side, slot N, I): {(kind, index, dx, dy)}} from the edge-pin builds."""
    pin_io, pat = {}, {}
    for f in ("edgeio.json", "edgeio202.json"):
        p = os.path.join(OUT, f)
        if not os.path.exists(p):
            continue
        for name, locs in json.load(open(p))["builds"].items():
            for i, w in enumerate(locs):
                if w.startswith("IO_DATAIN") and i + 1 < len(locs):
                    pin_io[name.split("@")[0]] = w
                    a, b = NODE.match(w), NODE.match(locs[i + 1])
                    if a and b:
                        k = (side(int(a[2]), int(a[3])), int(a[4]), int(a[5]))
                        pat.setdefault(k, set()).add((b[1], int(b[5]), int(b[2]) - int(a[2]), int(b[3]) - int(a[3])))
    return pin_io, pat


def plan(npads: int | None = None, only: str | None = None, part: tuple | None = None):
    pin_io, pat = observations()
    probes = []
    import xdev
    taken = set(xdev.VIDOR_PINS.values())               # the design's other pins: moving D onto one fails (r3-208)
    for pin, io in sorted(pin_io.items()):
        if (only and pin != only) or pin in taken:
            continue
        a = NODE.match(io)
        x, y = int(a[2]), int(a[3])
        cands = set(pat.get((side(x, y), int(a[4]), int(a[5])), ()))
        if WIRES:
            # #65 second-slot probes: these wires from every pin whose I/O tile is within WIRES_R tiles (the targeted
            # window, a wire's span, left 323 wires with one bonded slot tried)
            for w in WIRES:
                m_ = NODE.match(w)
                wx, wy = int(m_[2]), int(m_[3])
                if abs(wx - x) + abs(wy - y) <= WIRES_R:
                    cands.add((m_[1], int(m_[5]), wx - x, wy - y))
        elif TARGETED:
            # #65 (2026-12-19, corrected): the not-yet-supported source wires within a wire's span of the I/O tile.  A
            # wire is named by its lowest coordinate, so one driven inward from the north row (Y29) is C4_*_Y25..Y28 and
            # one driven west from the east column is R4_X37..X41 (the --exhaustive set, the adjacent row only, missed
            # them: r3-212 tested 864 of ~4,600 such wires)
            sd = side(x, y)
            for w in UNSUP:
                m_ = NODE.match(w)
                if not m_:
                    continue
                wx, wy = int(m_[2]), int(m_[3])
                near_ = ((sd == "W" and wx <= 1 and abs(wy - y) <= 1) or (sd == "E" and wx >= 37 and abs(wy - y) <= 1)
                         or (sd == "N" and wy >= 25 and abs(wx - x) <= 1) or (sd == "S" and wy <= 1 and abs(wx - x) <= 1))
                if near_:
                    cands.add((m_[1], int(m_[5]), wx - x, wy - y))
        elif EXHAUSTIVE:
            # #65 (2026-12-19): every R4 / C4 wire starting in the LABs next to the I/O tile (the observed patterns only
            # held what Quartus happened to choose: 20,949 edge switches' wires were never a candidate)
            sd = side(x, y)
            near = ([(1, y + d) for d in (-1, 0, 1)] if sd == "W" else [(40, y + d) for d in (-1, 0, 1)] if sd == "E"
                    else [(x + d, 1) for d in (-1, 0, 1)] if sd == "S" else [(x + d, 28) for d in (-1, 0, 1)])
            for (lx, ly) in near:
                for kind, n in (("R4", 32), ("C4", 32)):
                    for i in range(n):
                        cands.add((kind, i, lx - x, ly - y))
        for kind, idx, dx, dy in sorted(cands):
            probes.append((pin, io, f"{kind}_X{x + dx}_Y{y + dy}_N0_I{idx}"))
    # negative controls (r3-206 smoke: 8 / 8 honoured, nothing showed a refusal can be seen): per pin, two wires far
    # from its I/O block (the same kind and index 8 LABs inward) that no I/O block can drive; tagged "control"
    ctl = []
    for pin in sorted({p[0] for p in probes}):
        mine = [p for p in probes if p[0] == pin]
        for _pin, io, w in mine[:2]:
            m_, a = NODE.match(w), NODE.match(io)
            x, y = int(m_[2]), int(m_[3])
            dx, dy = {"W": (8, 0), "E": (-8, 0), "S": (0, 8), "N": (0, -8)}[side(int(a[2]), int(a[3]))]
            ctl.append((pin, io, f"{m_[1]}_X{x + dx}_Y{y + dy}_N0_I{m_[5]}", True))
    probes = [p + (False,) for p in probes] + ctl
    if npads:
        keep = sorted({p[0] for p in probes})[:npads]
        probes = [p for p in probes if p[0] in keep]
    if part:
        k, n = part
        pins = sorted({p[0] for p in probes})
        keep = set(pins[k::n])
        probes = [p for p in probes if p[0] in keep]
    return probes


def one(pin: str, io: str, w: str, control: bool = False, seed: int = 778):
    import forcemeasure as FM
    import fzreduce as R
    import rcfforce as F
    import xdev
    rec = {"pin": pin, "io": io, "wire": w, "control": control}
    try:
        conts = FM.continuations(w)
    except Exception as ex:                               # noqa: BLE001
        conts, rec["error"] = [], f"continuations: {str(ex)[:120]}"
    if not conts:
        rec.setdefault("error", "no continuation from the wire in the switch model")
        return rec
    (sx, sy), suffix = conts[0]
    mk = xdev.FZ_MASKS.index("6969")
    # one build per probe (its own seed: probes sharing a pin and a LAB ran in the same work directory at once, r3-206)
    job = xdev.Job("c10_016", f"fz:{seed}:" + "_".join(map(str, (sx, sy, 16, sx, sy, 20, mk, 3))), (10, 10, 0),
                   f"vidor+D-{pin}")
    try:
        pr = F.Project(job, R.ROOT)
        old = F.branches(pr.base_rcf)["D~input"][0][0]
        # the RCF lists a pin's route from the first wire after its I/O block (the block is the signal's source), so
        # the forced route is the candidate wire, then the continuation (r3-206's smoke test)
        path = [w] + suffix
        rec["base first wire"] = old[0] if old else None
        # "rcf error at hop K" counts the written block's lines: hop 1 is the I/O block -> wire hop where the base
        # block starts with the IO_DATAIN line (force_batch keeps it), hop 0 where it doesn't (r3-208)
        m_ = re.search(r"signal_name = D~input \{\n\s*(\S+)", pr.base_rcf)
        rec["wire hop"] = 1 if (m_ and m_[1].startswith("IO_DATAIN")) else 0
        fits = pr.force_batch([("D~input", old, path, "DATAD")])
        rec["honoured"] = bool(fits and fits[0][0])
        rec["message"] = (fits[0][1] if fits else "")[:200]
        rec["path"] = path
    except (SystemExit, Exception) as ex:                 # noqa: BLE001  (a failed base build raises SystemExit: r3-208)
        rec["error"] = str(ex)[:200]
    return rec


def main() -> int:
    a = sys.argv[1:]
    npads = int(a[a.index("--pads") + 1]) if "--pads" in a else None
    only = a[a.index("--only") + 1] if "--only" in a else None
    part = tuple(int(x) for x in a[a.index("--part") + 1].split("/")) if "--part" in a else None   # K/N: every Nth pin from K
    probes = plan(npads, only, part)
    if "--skip" in a:                                    # probes already run (an earlier iomux output)
        done = set(json.load(open(os.path.join(OUT, a[a.index("--skip") + 1]))))
        probes = [p_ for p_ in probes if f"{p_[0]}|{p_[1]}->{p_[2]}" not in done]
    pins = sorted({p[0] for p in probes})
    if "--plan" in a:
        print(f"{len(probes)} probes over {len(pins)} pins; candidates per pin: "
              f"{min((sum(p[0] == q for p in probes) for q in pins), default=0)}-"
              f"{max((sum(p[0] == q for p in probes) for q in pins), default=0)}")
        return 0
    jobs = int(a[a.index("--jobs") + 1]) if "--jobs" in a else 8
    dst = os.path.join(OUT, a[a.index("--out") + 1] if "--out" in a else "iomux.json")
    res = {}
    with cf.ProcessPoolExecutor(jobs) as ex:
        for r in ex.map(one, *zip(*probes), range(7780000, 7780000 + len(probes))):
            res[f"{r['pin']}|{r['io']}->{r['wire']}"] = r
            if len(res) % 200 == 0:                      # saved as it goes: a stopped run keeps its results (2026-12-19)
                json.dump(res, open(dst, "w"), indent=0)
    json.dump(res, open(dst, "w"), indent=0)
    cr = [r for r in res.values() if r.get("control") and "error" not in r]
    print(f"negative controls: {len(cr)} run, {sum(1 for r in cr if r.get('honoured'))} honoured (must be 0)")
    res = {k: r for k, r in res.items()}
    h = sum(1 for r in res.values() if r.get("honoured") and not r.get("control"))
    rf = sum(1 for r in res.values() if r.get("honoured") is False)
    er = sum(1 for r in res.values() if "error" in r)
    print(f"{len(res)} probes over {len(pins)} pins: honoured {h}, refused {rf}, not run {er} -> {dst}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
