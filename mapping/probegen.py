#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Issue #5 (b): validation designs aimed at goal-C class keys no validated design has exercised.

For each unexercised class key (out/strict_class_keys.json: the strict database's keys minus those validated designs used)
an instance u -> v inside the measured area (X4-X9, Y8-Y14) whose source and destination can be reached in at most one
certified hop: a source LE whose buffer is u or drives u, and a destination LAB whose line is v or is fed from v.  The probe:

    module probeN(input wire K, A, B, C, D, output wire Q);   p <= A^B^C^D (placed freely, pin-fed)
      s <= p ^ t   pinned at the source LE                    t <= s ^ p   pinned at a destination LE
      Q = t & ~p   (the output LE, placed by the flow; not p ^ t, which synthesis would share with s)

so the net s -> t has the target switch on its natural path.  Each probe runs through the normal strict flow
(flow/design.py --strict, with C10LP_PIN_NETS) and its Quartus cross-check; it counts for the key only when the decoded
file actually contains the target switch (the router stays free).

  probegen.py [--n N] [--seed S]                  -> out/probe/probeK.v, probeK_pins.json, out/probe/probes.json
  probegen.py --run [--jobs J] [--out NAME]       -> out/strictval_probe.json (design.py per probe; decode; cross-check)
  probegen.py --lecfg HELD.json [--n N] [--seed S] then --run --standard [--out NAME]   (#51, Kepler's point 3: keys
                                                   held for the LE-configuration verdict; standard mode, no certificate)
  probegen.py --targets SWITCHES.json [--n N] [--seed S]  (#55: given switches, one probe each; C10LP_GOALD=1)
  probegen.py --few KEYS.json [--n N] [--seed S]  (#51: goal-D keys with 1-2 switches on the die, at their positions;
                                                   run both steps with C10LP_GOALD=1)
"""
from __future__ import annotations

import json
import os
import random
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping", "nextpnr")]
OUT = os.path.join(HERE, "out")
PD = os.path.join(OUT, "probe")
AREA = (4, 8, 9, 14)


def ok(st, u, v):
    return not st.status(u, v).startswith("not")


def plan(n, seed, few=None, lecfg=None, targets=None):
    import stwalk
    import strictgap as SG
    st = SG.st
    inst = {}
    if lecfg:
        # #51, Kepler's point 3: keys held because their only unexplained cells are the source LE's configuration
        # (a JSON {key: solved entry with die_positions}); run in standard mode (--standard): the switch isn't
        # certified, the Quartus cross-check shows whether our assembler writes what Quartus writes
        import classsolve as CS
        labs = sorted(SG.labs)
        for k, e in json.load(open(lecfg)).items():
            f = k.split("|")
            v = e["die_positions"][0]
            pv = CS.parse(v)
            inst[k] = (f"{f[0]}_X{pv[1] + int(f[2])}_Y{pv[2] + int(f[3])}_N0_I{f[1]}", v)
        print(f"{len(inst)} held keys from {lecfg}")
    elif targets:
        # #55 (Kepler's condition 3): given switches (a JSON list of "u->v"), each a probe of its own, so designs use
        # switches random batches rarely reach (run with C10LP_GOALD=1)
        labs = sorted(SG.labs)
        for h in json.load(open(targets)):
            u, v = h.split("->")
            if ok(st, u, v):
                inst[h] = (u, v)
        print(f"{len(json.load(open(targets)))} target switches from {targets}; {len(inst)} certifiable")
    elif few:
        # #51 (Kepler): goal-D keys with 1-2 switches on the die (a JSON list of keys), at their own die positions;
        # source and destination searched over the whole die (run with C10LP_GOALD=1)
        import classsolve as CS
        acc = json.load(open(os.path.join(OUT, "measured_classsolve_accepted.json")))
        labs = sorted(SG.labs)
        for k in json.load(open(few)):
            f = k.split("|")
            for v in acc.get(k, {}).get("die_positions", []):
                pv = CS.parse(v)
                u = f"{f[0]}_X{pv[1] + int(f[2])}_Y{pv[2] + int(f[3])}_N0_I{f[1]}"
                if ok(st, u, v):
                    inst[k] = (u, v)
                    break
        print(f"{len(json.load(open(few)))} keys from {few}; {len(inst)} with a certifiable instance")
    else:
        keys = json.load(open(os.path.join(OUT, "strict_class_keys.json")))
        todo = set(keys["strict_class_keys"]) - set(keys["exercised"])
        labs = sorted(p for p in SG.labs if AREA[0] <= p[0] <= AREA[2] and AREA[1] <= p[1] <= AREA[3])
        for (x, y) in labs:
            for s_, d_ in stwalk.tile(x, y, strict=True):
                u, v = SG.absn(s_, x, y), SG.absn(d_, x, y)
                if not (u and v):
                    continue
                k = st.class_key(u, v)[0]
                if k in todo and k not in inst and ok(st, u, v):
                    inst[k] = (u, v)
        print(f"{len(todo)} unexercised class keys; {len(inst)} with an instance inside the measured area")
    rnd = random.Random(seed)
    keys_ = sorted(inst)
    rnd.shuffle(keys_)
    parse = lambda w: (w.split("_X")[0], int(w.split("_X")[1].split("_")[0]), int(w.split("_Y")[1].split("_")[0]))
    probes = []
    for k in keys_:
        if len(probes) >= n:
            break
        u, v = inst[k]
        ku, xu, yu = parse(u)
        kv, xv, yv = parse(v)
        src = None
        if ku == "LE_BUFFER":
            b = int(u.rsplit("_I", 1)[1])
            src = (xu, yu, b & ~1)
        else:
            for (x, y) in sorted(labs, key=lambda p: abs(p[0] - xu) + abs(p[1] - yu))[:9]:
                for b in range(32):
                    if ok(st, f"LE_BUFFER_X{x}_Y{y}_N0_I{b}", u):
                        src = (x, y, b & ~1)
                        break
                if src:
                    break
        if src is None and targets:
            # (#55, mirror of the destination search: an R4 / C4 source no LE drives directly: an LE that reaches it
            # through one more certified hop w -> u; the router is steered by prefer.json)
            import stwalk
            for (x, y) in sorted(labs, key=lambda p: abs(p[0] - xu) + abs(p[1] - yu))[:9]:
                for s_, d_ in stwalk.tile(x, y, strict=True):
                    w_, b2 = SG.absn(s_, x, y), SG.absn(d_, x, y)
                    if b2 != u or not w_ or w_.startswith("LE_BUFFER"):
                        continue
                    pw = parse(w_)
                    for (x2, y2) in sorted(labs, key=lambda p: abs(p[0] - pw[1]) + abs(p[1] - pw[2]))[:4]:
                        for bb in range(32):
                            if ok(st, f"LE_BUFFER_X{x2}_Y{y2}_N0_I{bb}", w_):
                                src = (x2, y2, bb & ~1)
                                break
                        if src:
                            break
                    if src:
                        break
                if src:
                    break
        dst = None
        if kv == "LOCAL_INTERCONNECT" and (xv, yv) in SG.labs:
            dst = (xv, yv)
        else:
            for (x, y) in sorted(labs, key=lambda p: abs(p[0] - xv) + abs(p[1] - yv))[:9]:
                if any(ok(st, v, f"LOCAL_INTERCONNECT_X{x}_Y{y}_N0_I{j}") for j in range(48)):
                    dst = (x, y)
                    break
            if dst is None and targets:
                # (#55: an R4 / C4 target often feeds no line directly: a LAB reached through one more certified hop;
                # the router is steered onto the target by prefer.json, so the destination only has to be reachable)
                import stwalk
                cand = set()
                for (x, y) in sorted(labs, key=lambda p: abs(p[0] - xv) + abs(p[1] - yv))[:9]:
                    for s_, d_ in stwalk.tile(x, y, strict=True):
                        a_, b_ = SG.absn(s_, x, y), SG.absn(d_, x, y)
                        if a_ == v and b_:
                            cand.add(b_)
                for w in sorted(cand):
                    pw = parse(w)
                    for (x, y) in sorted(labs, key=lambda p: abs(p[0] - pw[1]) + abs(p[1] - pw[2]))[:4]:
                        if any(ok(st, w, f"LOCAL_INTERCONNECT_X{x}_Y{y}_N0_I{j}") for j in range(48)):
                            dst = (x, y)
                            break
                    if dst:
                        break
        if not (src and dst):
            continue
        dn = 0 if (dst[0], dst[1], 0) != src else 2
        probes.append({"key": k, "hop": f"{u}->{v}", "src": list(src), "dst": [dst[0], dst[1], dn]})
    os.makedirs(PD, exist_ok=True)
    for i, p in enumerate(probes):
        name = f"probe{seed}_{i}"
        p["top"] = name
        open(os.path.join(PD, f"{name}.v"), "w").write(
            f"// issue #5 probe for class key {p['key']}: {p['hop']}\n"
            f"module {name}(input wire K, input wire A, input wire B, input wire C, input wire D, output wire Q);\n"
            "  reg p = 0, s = 0, t = 0;\n"
            "  always @(posedge K) begin p <= A ^ B ^ C ^ D; s <= p ^ t; t <= s ^ p; end\n"
            "  assign Q = t & ~p;\nendmodule\n")
        json.dump({"s": p["src"], "t": p["dst"]}, open(os.path.join(PD, f"{name}_pins.json"), "w"))
    json.dump(probes, open(os.path.join(PD, "probes.json"), "w"), indent=1)
    json.dump(sorted(p["hop"] for p in probes), open(os.path.join(PD, "prefer.json"), "w"))   # (C10LP_PREFER)
    print(f"{len(probes)} probes -> out/probe/")


STANDARD = False


def routed_hops(top):
    """The hops (u -> v, our node names) of nextpnr's routed design out/npnr_<top>_routed.json (as npnr2asm reads it)."""
    import npnr2asm as NA
    p = os.path.join(OUT, f"npnr_{top}_routed.json")
    if not os.path.exists(p):
        return set()
    mod = next(iter(json.load(open(p))["modules"].values()))
    out = set()
    for n in mod["netnames"].values():
        parts = n.get("attributes", {}).get("ROUTING", "").split(";")
        for i in range(0, len(parts) - 2, 3):
            if parts[i + 1]:
                t, dst, src = parts[i + 1].split("/")
                cv = lambda w: (lambda m: NA.node(int(m[1]), int(m[2]), m[3]) if m else None)(NA.TW.match(f"{t}/{w}"))
                a_, b_ = cv(src), cv(dst)
                if a_ and b_:
                    out.add(f"{a_}->{b_}")
    return out


def run_one(p):
    import sdecode
    top = p["top"]
    rec = {"key": p["key"], "hop": p["hop"]}
    t0 = time.time()
    env = dict(os.environ, C10LP_PIN_NETS=os.path.join(PD, f"{top}_pins.json"), NPNR_PAR="2")
    # its own process group: on the time limit the whole build (design.py, nextpnr and its helpers) is stopped, and the
    # probe is recorded as timed out (2026-12-16: an uncaught timeout ended the run and left nextpnr orphans)
    cmd = [sys.executable, "flow/design.py", os.path.join(PD, f"{top}.v"), top] + ([] if STANDARD else ["--strict"])
    pr = subprocess.Popen(cmd, cwd=HERE,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=env, start_new_session=True)
    try:
        out_, err_ = pr.communicate(timeout=3600)
    except subprocess.TimeoutExpired:
        import signal
        os.killpg(pr.pid, signal.SIGKILL)
        pr.communicate()
        rec.update(certified=False, identical=False, why="timed out (3600 s)", seconds=round(time.time() - t0))
        return top, rec
    r = subprocess.CompletedProcess(pr.args, pr.returncode, out_, err_)
    o = r.stdout + r.stderr
    if STANDARD:
        # standard mode: nothing is certified; identical = the Quartus cross-check passed; the target's use read from
        # nextpnr's routed design (the decoder can't see a switch outside its tables)
        rec["certified"] = None
        rec["identical"] = r.returncode == 0 and "all checks PASS" in o
        rec["why"] = next((ln for ln in o.splitlines() if "FAILED" in ln or "refused" in ln), "")[:200]
        rec["target used"] = p["hop"] in routed_hops(top)
        rec["seconds"] = round(time.time() - t0)
        return top, rec
    rec["certified"] = "certified by construction" in o and "STRICT: REFUSED" not in o
    rec["identical"] = r.returncode == 0 and rec["certified"]
    rec["why"] = next((ln for ln in o.splitlines() if "FAILED" in ln or "REFUSED" in ln or "refused" in ln), "")[:200]
    rbf = os.path.join(OUT, f"ypnr_{top}.rbf")
    if rec["certified"] and os.path.exists(rbf):
        d = sdecode.Decoder().decode(open(rbf, "rb").read())
        used = {f"{u}->{v}" for u, v in d["switches"] if isinstance(u, str) and isinstance(v, str)}
        rec["target used"] = p["hop"] in used
        rec["switches"] = sorted(used)
    rec["seconds"] = round(time.time() - t0)
    return top, rec


def main() -> int:
    a = sys.argv[1:]
    opt = lambda k, d: a[a.index(k) + 1] if k in a else d
    if "--run" not in a:
        plan(int(opt("--n", "100")), int(opt("--seed", "1")), opt("--few", None), opt("--lecfg", None), opt("--targets", None))
        return 0
    global STANDARD
    STANDARD = "--standard" in a
    probes = json.load(open(os.path.join(PD, "probes.json")))
    dst = os.path.join(OUT, opt("--out", "strictval_probe.json"))
    res = json.load(open(dst)) if os.path.exists(dst) else {}
    from concurrent.futures import ThreadPoolExecutor, as_completed
    with ThreadPoolExecutor(int(opt("--jobs", "3"))) as ex:
        # saved as each probe finishes (in order, one slow probe held back every later result)
        for fu in as_completed([ex.submit(run_one, p) for p in probes if p["top"] not in res]):
            top, rec = fu.result()
            res[top] = rec
            print(top, {k: rec[k] for k in ("certified", "identical", "target used") if k in rec}, rec["why"][:80], flush=True)
            json.dump(res, open(dst, "w"), indent=1)
    if STANDARD:
        i_ = [r for r in res.values() if r["identical"]]
        print(f"{len(res)} probes (standard mode): {len(i_)} Quartus-identical, "
              f"{sum(1 for r in i_ if r.get('target used'))} of them routed their target switch")
        return 0
    c = [r for r in res.values() if r["certified"]]
    print(f"{len(res)} probes: {len(c)} certified, {sum(1 for r in c if r['identical'])} Quartus-identical, "
          f"{sum(1 for r in c if r.get('target used'))} used their target switch")
    return 0


if __name__ == "__main__":
    sys.exit(main())
