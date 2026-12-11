#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Goal D: find what makes Quartus set an extra cell in a mux, by reduction (external review, PR #1, test A).

For a fuzz build (mapping/rcffuzz.py) in which a hop u -> v with an accepted code also had one of the mux's other cells
set (mapping/holdout.py: "missing"), rebuild the same design with fewer nets and see whether the cell stays:
  0. rebuild with every net, each source net forced along its original back-annotated route (the original's masks and
     LE locations; the XOR tree is placed by Quartus as before): the cell must come back (else: the cause is outside
     what a rebuild reproduces, and the reduction stops);
  1. the target's net alone;
  2. halving: keep the half of the other nets with which the cell stays, until one net is left or neither half keeps
     it (then the cause needs nets from both halves; the remaining set is reported).
Each step's bitstream is reduced to (frame, row) cells and compared with the original's around v.

  fzreduce.py [--cases N] [--jobs J]          (reads out/<HOLDOUT_REPORT>, the fuzz builds in out/fuzz_corpus)
                                              -> out/fzreduce.json
"""
from __future__ import annotations

import collections
import json
import os
import random
import re
import sys
from concurrent.futures import ThreadPoolExecutor

import numpy as np

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping")]
OUT = os.path.join(HERE, "out")
FUZZ = os.environ.get("C10LP_FUZZ", os.path.join(OUT, "fuzz_corpus"))
ROOT = os.path.join(os.environ.get("CLAUDE_JOB_DIR", OUT), "tmp", "fzreduce")
BUF = re.compile(r"LE_BUFFER_X(\d+)_Y(\d+)_N0_I(\d+)")
LOC = re.compile(r"LOCAL_LINE_X(\d+)_Y(\d+)_N0_I(\d+)")


def le_of(node):
    """The LE (x, y, n) whose output a route starts at: LE n has buffers n and n + 1, and local line n / 2."""
    m = BUF.match(node)
    if m:
        return int(m[1]), int(m[2]), int(m[3]) // 2 * 2
    m = LOC.match(node)
    if m:
        return int(m[1]), int(m[2]), 2 * int(m[3])
    raise ValueError(f"route starts at {node}")


def original(name):
    """(seed, entries [(sx, sy, sn, tx, ty, tn, mask index)], s paths [node lists]) of a fuzz build, from its route file."""
    import xdev
    r = json.load(open(os.path.join(FUZZ, name)))
    paths = {k.split("#")[0]: [n[0] for n in p] for k, p in r["paths"].items() if k.endswith("#0")}
    n = sum(1 for k in paths if k.startswith("s["))
    ent, sp = [], []
    for i in range(n):
        s_, d_ = paths.get(f"s[{i}]"), paths.get(f"d[{i}]")
        if not s_ or not d_:
            raise ValueError(f"net {i} incomplete")
        ent.append(le_of(s_[0]) + le_of(d_[0]))
        sp.append(s_)
    # the seed: the digits after "fz" up to the first entry
    m = re.match(r"c10_016__fz(\d+?)" + "_".join(map(str, ent[0])) + r"(-|$|_)", r["job"])
    if not m:
        raise ValueError("seed not found in the name")
    seed = int(m[1])
    rnd = random.Random(seed)
    masks = [xdev.FZ_MASKS.index(rnd.choice(xdev.FZ_MASKS)) for _ in ent]
    # the name's spelled-out entries (where not hashed away) must agree with the ones read from the routes
    spelled = r["job"].split("__fz", 1)[1].split("-h")[0]
    want = str(seed) + "-".join("_".join(map(str, e)) for e in ent)
    if not want.startswith(spelled.rstrip("-_")) and not spelled.startswith(want[:len(spelled)].rstrip("-_")):
        raise ValueError("entries read from the routes don't match the name")
    return seed, [e + (mk,) for e, mk in zip(ent, masks)], sp


def cells(rbf: bytes, zero) -> set:
    import classsolve as CS
    import lutpos
    a = np.frombuffer(rbf, dtype=np.uint8)
    d = a & ~zero
    out = set()
    for o in np.nonzero(d)[0]:
        if o < 32:
            continue
        f, i = divmod(int(o) - 32, 255)
        if i >= 253:                                     # the frame's CRC-16, not configuration (classsolve._one)
            continue
        for p in range(8):
            if d[o] >> p & 1 and p in lutpos.PLANE_START:
                out.add(f * CS.ROW + i + lutpos.PLANE_START[p])
    return out


def port_of(path, dst):
    """The destination input the fuzzer forced (rcffuzz.Planner.net): the first input the final line feeds at the
    destination LE's slot parity, from out/limux_dw.json."""
    global _LI
    if _LI is None:
        dw = json.load(open(os.path.join(OUT, "limux_dw.json")))
        _LI = {k for k in (dw.get("codes", dw) if isinstance(dw, dict) else dw) if k.startswith("LI|")}
    import rcffuzz
    line = int(path[-1].rsplit("_I", 1)[1])
    ports = [q for q in range(4) if f"LI|{line}|{q}|{(dst[2] // 2) % 2}" in _LI]
    return rcffuzz.PHYS[ports[0]] if ports else None


_LI = None


XYN = re.compile(r"_X(\d+)_Y(\d+)_")


def near_hops(paths, v, skip=()):
    """Every routed hop (a, b) of any signal with an end within one LAB of v (Kepler, PR #1), as (signal, a, b);
    signals in `skip` (the forced source nets) left out when skip is given."""
    pv = XYN.search(v)
    x0, y0 = int(pv[1]), int(pv[2])
    out = set()
    for sg, ps in paths.items():
        if sg in skip:
            continue
        for p_ in ps:
            for a_, b_ in zip(p_, p_[1:]):
                for n_ in (a_, b_):
                    m_ = XYN.search(n_)
                    if m_ and abs(int(m_[1]) - x0) <= 1 and abs(int(m_[2]) - y0) <= 1:
                        out.add((sg, a_, b_))
                        break
    return out


def rebuild(seed, ent, sp, keep, tag):
    """Build the design with nets `keep` (indices into ent), each forced along its original route.  Returns
    (cells or None, honoured [bool per kept net], message)."""
    import rcfforce as F
    import xdev
    sub = [ent[i] for i in keep]
    spec = "-".join("_".join(map(str, e)) for e in sub)
    job = xdev.Job("c10_016", f"fz:{seed}:{spec}", (10, 10, 0), "vidor")
    try:
        pr = F.Project(job, ROOT)
    except (SystemExit, Exception) as e:                 # noqa: BLE001
        return None, [], f"base: {str(e)[:120]}", {}
    brs = F.branches(pr.base_rcf)
    probes = []
    for j, i in enumerate(keep):
        sig = f"s[{j}]"
        if sig in brs and len(brs[sig]) == 1:
            probes.append((sig, brs[sig][0][0], sp[i], port_of(sp[i], ent[i][3:6])))
    try:
        fits, rbf = pr.force_batch(probes, want_rbf=True)
    except Exception as e:                               # noqa: BLE001
        return None, [], f"fit: {str(e)[:120]}", {}
    if not rbf:
        return None, [], "no bitstream", {}
    routes = {sg: [p_ for p_, _d in bl] for sg, bl in (getattr(pr, "last_routes", None) or {}).items()}
    return cells(rbf, ZERO), [bool(ok) for ok, _m in fits], "ok", routes


ZERO = None


def case(c):
    import classsolve as CS
    ks, name, v, miss = c
    k = ks.split("|")
    pv = CS.parse(v)
    u = f"{k[0]}_X{pv[1] + int(k[2])}_Y{pv[2] + int(k[3])}_N0_I{k[1]}"
    f0, l0 = ANC[(pv[1], pv[2])]
    want = {(f0 + fr) * CS.ROW + l0 + rr for fr, rr in miss}
    code = {(f0 + fr) * CS.ROW + l0 + rr for fr, rr in SOL[ks]["code"]}
    rec = {"key": ks, "build": name, "v": v, "u": u, "missing": miss, "steps": []}
    try:
        seed, ent, sp = original(name)
    except Exception as e:                               # noqa: BLE001
        rec["error"] = f"original: {e}"
        return rec
    tgt = [i for i, p in enumerate(sp) if any(a == u and b == v for a, b in zip(p, p[1:]))]
    if not tgt:
        rec["error"] = "target hop not on any source net's route"
        return rec
    t = tgt[0]
    orig = cells(open(os.path.join(FUZZ, name[:-len(".route.json")] + ".rbf"), "rb").read(), ZERO)
    ro = json.load(open(os.path.join(FUZZ, name)))
    opaths = collections.defaultdict(list)
    for k_, p_ in ro["paths"].items():
        opaths[k_.split("#")[0]].append([n[0] for n in p_])
    forced_o = {f"s[{i}]" for i in range(len(ent))}
    # unforced hops near v, by route only (signal names change with the net numbering of a subset)
    onear = {(a_, b_) for _s, a_, b_ in near_hops(opaths, v, forced_o)}
    rec["original has the cell"] = want <= orig

    def step(keep, label):
        cs, hon, msg, routes = rebuild(seed, ent, sp, sorted(keep), f"{label}")
        j = sorted(keep).index(t)
        forced = {f"s[{q}]" for q in range(len(keep))}
        near = {(a_, b_) for _s, a_, b_ in near_hops(routes, v, forced)}
        kept_src = {(a_, b_) for q in keep for a_, b_ in zip(sp[q], sp[q][1:])}
        r = {"step": label, "nets": len(keep), "msg": msg,
             "target honoured": bool(hon[j]) if j < len(hon) else False,
             "code set": bool(cs) and code <= cs, "cell set": bool(cs) and want <= cs,
             # Kepler (PR #1): did the unforced routes near v stay as in the original (a negative step is only
             # meaningful if they did, or if what moved is gone with the removed nets)
             "unforced near v: new hops": sorted(near - onear - kept_src)[:12],
             "unforced near v: original hops gone": len((onear - near)),
             "_routes": routes}
        rec["steps"].append(r)
        return r

    others = [i for i in range(len(ent)) if i != t]
    r0 = step(set(range(len(ent))), "all nets, forced")
    if not (r0["target honoured"] and r0["code set"] and r0["cell set"]):
        rec["result"] = "the rebuild doesn't reproduce the cell" if r0["target honoured"] else "target not honoured"
        return rec
    r1 = step({t}, "the target's net alone")
    alone = r1["target honoured"] and r1["cell set"]
    keep = [] if alone else others
    if alone:
        rec["result"] = "the target's net alone sets the cell"
    while len(keep) > 1 and len(rec["steps"]) < 24:
        a_, b_ = keep[:len(keep) // 2], keep[len(keep) // 2:]
        with ThreadPoolExecutor(2) as ex:
            ra, rb = ex.map(lambda h: step(set(h[1]) | {t}, h[0]), [("half A", a_), ("half B", b_)])
        if ra["target honoured"] and ra["cell set"]:
            keep = a_
        elif rb["target honoured"] and rb["cell set"]:
            keep = b_
        else:
            rec["result"] = "neither half keeps the cell: the cause needs nets from both"
            break
    else:
        if not alone:
            rec["result"] = "reduced to one net" if len(keep) == 1 else "step limit"
    rec["cause nets"] = keep
    if alone:
        fin = r1["_routes"]
    elif len(keep) <= 8:                                   # confirm: the target with only the cause nets sets the cell
        rc_ = step(set(keep) | {t}, "confirm: the cause nets with the target")
        rec["confirmed"] = rc_["target honoured"] and rc_["cell set"]
        fin = rc_["_routes"]
    else:
        fin = None
    if fin is not None:
        # every routed hop within one LAB of v in the minimal design, forced or not, and the LEs v feeds
        rec["minimal design: hops near v"] = sorted(near_hops(fin, v))
        import xdev
        rec["minimal design: LEs"] = {str(i): {"src": ent[i][:3], "src mask": xdev.FZ_MASKS[ent[i][6]], "dst": ent[i][3:6],
                                               "dst mask": "5555 (dataa only)", "dst port": port_of(sp[i], ent[i][3:6]),
                                               "route": sp[i]} for i in sorted(set(keep) | {t})}
    rec["paths"] = {str(i): sp[i] for i in keep[:8]} | {"target": sp[t]}
    rec["entries"] = {str(i): ent[i] for i in keep[:8]} | {"target": ent[t]}
    return rec


def on_source_net(ks, name, v):
    """The hop is on a forced source net s[i] (only those are forced; a hop on a d[i] or XOR-tree route moves when
    nets are removed: r3-086 picked 5 such cases)."""
    import classsolve as CS
    k = ks.split("|")
    pv = CS.parse(v)
    u = f"{k[0]}_X{pv[1] + int(k[2])}_Y{pv[2] + int(k[3])}_N0_I{k[1]}"
    r = json.load(open(os.path.join(FUZZ, name)))
    return any(a_[0] == u and b_[0] == v for key_, p_ in r["paths"].items() if key_.startswith("s[")
               for a_, b_ in zip(p_, p_[1:]))


def vary(c):
    """For a case whose target's net alone sets the cell: rebuild that one-net design with one factor changed at a time
    (the source LUT mask; the destination LE in the line's LAB, with the input the line feeds there), and record
    whether the cell (and the code) is set: a factor the cell follows is the rule Quartus applies."""
    import classsolve as CS
    import xdev
    ks, name, v, miss = c
    k = ks.split("|")
    pv = CS.parse(v)
    u = f"{k[0]}_X{pv[1] + int(k[2])}_Y{pv[2] + int(k[3])}_N0_I{k[1]}"
    f0, l0 = ANC[(pv[1], pv[2])]
    want = {(f0 + fr) * CS.ROW + l0 + rr for fr, rr in miss}
    code = {(f0 + fr) * CS.ROW + l0 + rr for fr, rr in SOL[ks]["code"]}
    rec = {"key": ks, "build": name, "v": v, "u": u, "missing": miss, "variants": []}
    try:
        seed, ent, sp = original(name)
    except Exception as e:                               # noqa: BLE001
        rec["error"] = f"original: {e}"
        return rec
    tgt = [i for i, p in enumerate(sp) if any(a == u and b == v for a, b in zip(p, p[1:]))]
    if not tgt:
        rec["error"] = "target hop not on a source net"
        return rec
    t = tgt[0]
    e0, path = ent[t], sp[t]

    def one(label, e):
        if port_of(path, e[3:6]) is None:
            rec["variants"].append({"variant": label, "skipped": "the line feeds no input of that LE"})
            return
        cs, hon, msg, _r = rebuild(seed, [e], [path], [0], label)
        rec["variants"].append({"variant": label, "msg": msg, "honoured": bool(hon and hon[0]),
                                "code set": bool(cs) and code <= cs, "cell set": bool(cs) and want <= cs})

    one("original", e0)
    for mi, mk in enumerate(xdev.FZ_MASKS):
        if mi != e0[6]:
            one(f"source mask {mk}", e0[:6] + (mi,))
    for n in range(0, 26, 2):
        if n != e0[5] and (e0[3], e0[4], n) != e0[:3]:
            one(f"destination LE N{n} (input {port_of(path, (e0[3], e0[4], n))})", e0[:5] + (n, e0[6]))
    return rec


def main() -> int:
    global ZERO, ANC, SOL
    import basegen as B
    a = sys.argv[1:]
    ncase = int(a[a.index("--cases") + 1]) if "--cases" in a else 4
    jobs = int(a[a.index("--jobs") + 1]) if "--jobs" in a else 4
    ZERO = np.frombuffer(open(os.path.join(OUT, "lo_quartus_0000.rbf"), "rb").read(), dtype=np.uint8)
    ANC = {(x, y): (f0, l0) for (x, y), f0, l0 in B.labs()}
    SOL = json.load(open(os.path.join(OUT, "measured_classsolve.json")))
    rep = json.load(open(os.path.join(OUT, os.environ.get("HOLDOUT_REPORT", "holdout_report_worker.json"))))["eval_failures"]
    # one case per switch kind pair, then more, each with a fuzz build present
    bykind = collections.defaultdict(list)
    for ks, e in sorted(rep.items()):
        for n, v, w, cs in e["where"]:
            if w == "missing" and os.path.exists(os.path.join(FUZZ, n)) and ks in SOL and on_source_net(ks, n, v):
                bykind[ks.split("|")[0] + "->" + ks.split("|")[4]].append((ks, n, v, cs))
                break
    cases = []
    only = [x for x in os.environ.get("FZ_KEYS", "").split(",") if x]
    if only:                                             # FZ_KEYS=key,key: these keys' first usable failing uses
        allc = [c_ for kd in bykind.values() for c_ in kd]
        for ks in only:
            for ks2, e in sorted(rep.items()):
                if ks2 != ks:
                    continue
                for n, v, w, cs in e["where"]:
                    if w == "missing" and os.path.exists(os.path.join(FUZZ, n)) and ks in SOL and on_source_net(ks, n, v):
                        cases.append((ks, n, v, cs))
                        break
        bykind.clear()
    while len(cases) < ncase and any(bykind.values()):
        for kd in sorted(bykind):
            if bykind[kd] and len(cases) < ncase:
                cases.append(bykind[kd].pop(0))
    if "--vary" in a:                                    # only the cases whose target's net alone sets the cell
        with ThreadPoolExecutor(jobs) as ex:
            res = list(ex.map(vary, cases))
        json.dump(res, open(os.path.join(OUT, "fzreduce_vary.json"), "w"), indent=1, default=list)
        for r in res:
            v_ = [x for x in r["variants"] if "cell set" in x and x["honoured"]]
            print(f"{r['key']}: {r.get('error') or ''} original {[x.get('cell set') for x in r['variants'][:1]]}; "
                  f"cell set in {sum(x['cell set'] for x in v_)} of {len(v_)} honoured variants; without it: "
                  f"{[x['variant'] for x in v_ if not x['cell set']][:12]}")
        return 0
    with ThreadPoolExecutor(jobs) as ex:
        res = list(ex.map(case, cases))
    for r in res:
        for s_ in r["steps"]:
            s_.pop("_routes", None)
    json.dump(res, open(os.path.join(OUT, "fzreduce.json"), "w"), indent=1, default=list)
    for r in res:
        print(f"{r['key']}  {r['build'][:40]}: {r.get('error') or r.get('result')}; "
              f"steps {[(s['step'], s['nets'], s['cell set']) for s in r['steps']]}")
    return 0


ANC = SOL = None

if __name__ == "__main__":
    sys.exit(main())
