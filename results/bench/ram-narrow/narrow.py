#!/usr/bin/env python3
"""rn106-run/narrow.py (#106, Tycho 1 Jan 05:00): what an unused RAM pin looks like, from ramp:sdpnWxD builds (c10lp-rn106, 4f0299e)
against the plain ramp:sdpold corpus (c10lp-ram106/out/builds, 9x512, same generator).

Pins: A0-A8 (write address, PORTAADDR), B0-B8 (read address, PORTBADDR), D0-D8 (data, PORTADATAIN), WE (PORTAWE), named by the
destination PORT in Quartus's back-annotated route; connected = a route ends at it; its line = the route's last wire.
1. Port codes per (site, pin, line) from the sdpold corpus (all seeds): the block-band cells set in every use (>= 5 uses), less the line's tap
   (cells set in every use of that line, whichever pin it feeds) and the cells set in every / over 80% of sdpold builds.  No size
   limit: one-cell codes stay.  SPEC (default 0.02): a code keeps only cells set in at most 2% of the site's sdpold builds that
   don't use that (pin, line); DET (default on, SPEC off): a code keeps only cells that are a function of the pin's line (set in all
   or none of the uses of each of its lines) (without either a pin's known cells are set in 44% of builds by unrelated routing: narrow4/5 baseline).
2. Unused pin of a narrow build: pass if every cell of every known code of that pin at that site is clear, except cells in the codes
   of the build's own connected (pin, line) pairs (a line's code is largely the same whichever pin it feeds).  Control: every connected
   pin of every narrow and 9x512 build gets the same test; passing as unused is a failure of the test.
3. Logical bit -> physical pin: the route's port names are the atom's (logical); the physical pin of a route is the pin whose
   (pin, line) code is set for the route's line; per size and bit the majority over all builds is the mapping, and every build's
   unused pins are the physical pins no mapped route reaches.
4. Against sdpold at the same site and seed: block-band cells outside the contents rows that differ; "consistent" = differs in
   >= 90% of that size's pairs (mode / width cells), the rest (routing) only counted.
5. Contents: each physical word and bit of the 9x512 layout read from the build, against the logical contents (xdev.rom_words r7 for
   W x D) through the pin mapping of (3), the unused address pins taken as A0 = 0 and A1-A8 = 1; every other position: set or clear.
  narrow.py OUT.json"""
import json, os, re, sys, glob, collections
OUTF = os.path.abspath(sys.argv[1])
RN = "/home/kalle/claude-c10lp-workdir/c10lp-rn106"; RB = "/home/kalle/claude-c10lp-workdir/c10lp-ram106/out/builds"
os.chdir(RN); sys.path[:0] = [RN + "/lib", RN + "/flow", RN + "/mapping"]
import m9kblock as B, m9kpatch, xdev
MINU = int(os.environ.get('MINU', '5')); SPEC = float(os.environ.get('SPEC', '1')); DET = os.environ.get('DET', '1') == '1'
SITES = ["X13_Y9", "X13_Y10", "X13_Y11", "X25_Y9", "X25_Y10", "X25_Y11"]
PINS = [f"A{k}" for k in range(9)] + [f"B{k}" for k in range(9)] + [f"D{k}" for k in range(9)] + ["WE"]


def cells(rbf, site):
    x, y = B._site(site); f0 = m9kpatch.F[x]
    return frozenset((f - f0, u) for f in range(f0 + B.FIRST, B.END[x]) for u, (b, p) in B._positions(y).items() if B.is_set(rbf, (f, b, p)))


def routes(rcf):
    """{pin: (line, signal)}"""
    out = {}
    for sig, bl in json.load(open(rcf))["nets"].items():
        for x in bl:
            port = x["dest"][1] or ""
            if not port.startswith("PORT") or not x["path"]:
                continue
            m = re.match(r"PORT([AB])ADDR\[(\d+)\]", port)
            # data: one atom per bit, each with PORTADATAIN[0]; the bit is the atom's (q_b[k] / ram_block..[k]), as m9kramports.uses()
            md = re.search(r"\|(?:q_[ab]|ram_block\w*?)\[?(\d+)", x["dest"][0] or "") if port.startswith("PORTADATAIN") else None
            pin = (m[1] + m[2]) if m else ("D" + md[1]) if md else "WE" if port == "PORTAWE" else None
            if pin:
                out[pin] = (x["path"][-1].rsplit("_N0_I", 1)[1], sig)
    return out


def load(pat):
    recs = []
    for f in sorted(glob.glob(pat)):
        rcf = f[:-4] + ".rcfroutes.json"
        if not os.path.exists(rcf):
            continue
        m = re.search(r"__ramp-(\w+?)-(X\d+_Y\d+)-s(\d+)__", f)
        if m[2] not in SITES:
            continue
        rb = open(f, "rb").read()
        recs.append({"mode": m[1], "site": m[2], "seed": int(m[3]), "cells": cells(rb, m[2]), "rbf": f, "pins": routes(rcf)})
    return recs


old = load(RB + "/*__ramp-sdpold-*.rbf")
print(len(old), "sdpold builds", collections.Counter(r["site"] for r in old), flush=True)
always = frozenset.intersection(*(r["cells"] for r in old))
cnt = collections.Counter(c for r in old for c in r["cells"])
most = frozenset(c for c, n in cnt.items() if n > 0.8 * len(old))      # as m9kramports: shared by nearly every build
uses = collections.defaultdict(list); lineuse = collections.defaultdict(list)
for i, r in enumerate(old):
    for p, (l, _s) in r["pins"].items():
        uses[r["site"], p, l].append(i); lineuse[r["site"], l].append((i, p))
codes = {}
bysite = collections.defaultdict(list); pinlines = collections.defaultdict(set)
for (site_, p_, l_) in uses:
    pinlines[site_, p_].add(l_)
for i, r in enumerate(old):
    bysite[r['site']].append(i)
tap = {(site, l): frozenset.intersection(*(old[i]["cells"] for i, _q in lu)) for (site, l), lu in lineuse.items()}
for (site, p, l), us in uses.items():
    if len(us) < MINU:
        continue
    # the pin side of (pin, line): set in every use, not in every use of the line whichever pin it feeds (its tap), nor in (nearly) every build
    com = frozenset.intersection(*(old[i]["cells"] for i in us)) - tap[site, l] - always - most
    if DET:
        # only cells that are a function of this pin's line: for every line of the pin with >= MINU uses, set in all or in none of its uses
        com = frozenset(c for c in com if all(sum(c in old[i]["cells"] for i in uses[site, p, l2]) in (0, len(uses[site, p, l2]))
                                              for l2 in pinlines[site, p] if len(uses[site, p, l2]) >= MINU))
    elif SPEC < 1:
        # specific cells only: set in at most SPEC of this site's sdpold builds that don't use (pin, line)
        uset = set(us); rest = [i for i in bysite[site] if i not in uset]
        com = frozenset(c for c in com if sum(c in old[i]["cells"] for i in rest) <= SPEC * len(rest))
    if com:
        codes[site, p, l] = com
known = collections.defaultdict(set)
for (site, p, l), c in codes.items():
    known[site, p] |= c
print(len(codes), "port codes;", "one-cell:", sum(len(c) == 1 for c in codes.values()), flush=True)

new = load(RN + "/out/builds/*__ramp-sdpn*.rbf")
print(len(new), "narrow builds", flush=True)
oldby = {(r["site"], r["seed"]): r for r in old}
# physical pins: the port names of the route are the atom's (logical); the physical pin of a route = the pin whose (pin, line) code is set
# for that line.  Per size and logical bit the majority over all builds is the mapping (point 3); every build is then read through it.
cand = collections.defaultdict(collections.Counter)
for r in new:
    size = r["mode"][4:]
    for p, (l, sig) in r["pins"].items():
        if p == "WE":
            continue
        c = [q for q in (f"{p[0]}{k}" for k in range(9)) if (r["site"], q, l) in codes and codes[r["site"], q, l] <= r["cells"]]
        cand[size, p][c[0] if len(c) == 1 else "ambiguous" if c else "no code set"] += 1
phys = {}
for (size, p), c in cand.items():
    best = [q for q, n in c.most_common() if q not in ("ambiguous", "no code set")]
    phys[size, p] = best[0] if best else p
PHYSINFO = {f"{size} {p}": {"physical": phys[size, p], "votes": dict(c.most_common())} for (size, p), c in sorted(cand.items())}
for r in new:
    size = r["mode"][4:]
    r["pins"] = {phys.get((size, p), p): v for p, v in r["pins"].items()}
res = {"physical pin per logical pin": PHYSINFO, "unused": collections.Counter(), "unused fail examples": [], "control": collections.Counter(), "mapping": {}, "per size": {}}
mapping = collections.defaultdict(collections.Counter)
diff = collections.defaultdict(collections.Counter); npair = collections.Counter()
content = collections.defaultdict(collections.Counter)
for r in new:
    size = r["mode"][4:]; w, d = (int(v) for v in size.split("x")); half = "even" if r["seed"] % 2 == 0 else "odd"
    conn = set(r["pins"]); unused = [p for p in PINS if p not in conn]
    ps = res["per size"].setdefault(size, collections.Counter())
    ps["builds"] += 1; ps["unused pins"] += len(unused)
    for p in unused:
        k = known.get((r["site"], p), set())
        if not k:
            res["unused"]["no known code at this site"] += 1; continue
        # cells explained by the build's own connected pins (a line's code is largely the same whichever pin it feeds)
        expl = set().union(*(codes.get((r["site"], q, r["pins"][q][0]), set()) for q in conn))
        setc = [c for c in k if c in r["cells"] and c not in expl]
        res["unused"][f"{half}: pass (all {len(k)} known cells clear)" if not setc else f"{half}: FAIL"] += 1
        ps["unused pass" if not setc else "unused fail"] += 1
        if setc:
            o = oldby.get((r["site"], r["seed"]))
            for c in setc:
                res["unused"]["fail cells: also set in sdpold same site+seed" if o and c in o["cells"] else "fail cells: not set in sdpold same site+seed"] += 1
        if setc and len(res["unused fail examples"]) < 20:
            res["unused fail examples"].append({"build": os.path.basename(r["rbf"]), "pin": p, "known cells": len(k), "set": len(setc)})
    for p in conn:
        k = known.get((r["site"], p), set())
        if k:
            # the same test as for an unused pin, with the other connected pins' codes explained away
            expl = set().union(*(codes.get((r["site"], q, r["pins"][q][0]), set()) for q in conn if q != p))
            res["control"]["narrow, connected pin passes as unused" if not any(c in r["cells"] and c not in expl for c in k) else "narrow, connected pin: some known cell set"] += 1
            # baseline: the unused-pin test on a connected pin with ALL connected codes, its own included, explained away: how often does
            # a known cell of some other line of this pin show up anyway (routing nearby, not this pin)?
            expl2 = expl | codes.get((r["site"], p, r["pins"][p][0]), set())
            res["control"]["baseline: connected pin, own code explained too, other known cells all clear" if not any(c in r["cells"] and c not in expl2 for c in k) else "baseline: connected pin, own code explained too, some other known cell set"] += 1
        own = codes.get((r["site"], p, r["pins"][p][0]))
        if own is not None:
            res["control"]["narrow, own (pin, line) code all set" if own <= r["cells"] else "narrow, own (pin, line) code NOT all set"] += 1
    for p, (l, sig) in r["pins"].items():
        m = re.match(r"([wad])\[(\d+)\]", sig)
        if m:
            mapping[f"D={d}"][f"{m[1]}[{m[2]}] -> {p}"] += 1
    o = oldby.get((r["site"], r["seed"]))
    if o:
        npair[size] += 1
        for c in (r["cells"] ^ o["cells"]):
            if c[0] < 0:
                diff[size][(c, c in r["cells"])] += 1
    # contents through the mapping: physical word of logical word i = sum of bit k of i at pin A(j)
    amap = {int(m[1]): int(p[1:]) for p, (l, sig) in r["pins"].items() if p[0] == "A" and (m := re.match(r"w\[(\d+)\]", sig))}
    dmap = {int(re.match(r"d\[(\d+)\]", sig)[1]): int(p[1:]) for p, (l, sig) in r["pins"].items() if p[0] == "D" and re.match(r"d\[(\d+)\]", sig)}
    words = xdev.rom_words("r7", w, d); rb = open(r["rbf"], "rb").read()
    phys = {}
    for i in range(d):
        # unused address pins: A0 as 0, A1-A8 as 1 (found on 8x128 / 9x64 / 9x32 X13_Y10 s200: word i at 512 - 2D + 2i)
        base = sum(1 << j for j in range(1, 9) if j not in amap.values())
        pw = base + sum(1 << amap[k] for k in range(d.bit_length() - 1) if i >> k & 1) if len(amap) == d.bit_length() - 1 else None
        if pw is None:
            break
        for b in range(w):
            if b in dmap:
                phys[pw, dmap[b]] = words[i] >> b & 1
    if not phys:
        content[size]["no mapping"] += 1; continue
    for pw in range(512):
        for pb in range(9):
            v = B.is_set(rb, m9kpatch.cell(r["site"], pw, pb))
            if (pw, pb) in phys:
                content[size]["used: as the contents" if v == phys[pw, pb] else "used: differs"] += 1
            else:
                content[size][f"unused word/bit: {'set' if v else 'clear'}"] += 1
res["mapping"] = {k: dict(v.most_common()) for k, v in sorted(mapping.items())}
res["vs sdpold, same site and seed"] = {}
for size, c in sorted(diff.items()):
    n = npair[size]
    cons = sorted([list(k[0]) + ["set in narrow" if k[1] else "clear in narrow"] for k, m in c.items() if m >= 0.9 * n])
    res["vs sdpold, same site and seed"][size] = {"pairs": n, "consistent differing cells (>= 90% of pairs)": len(cons),
                                                  "set in narrow": sum(x[2] == "set in narrow" for x in cons),
                                                  "other differing cells (routing), total over pairs": sum(m for k, m in c.items() if m < 0.9 * n),
                                                  "_cells (local only)": cons}
res["contents"] = {k: dict(v) for k, v in sorted(content.items())}
res["unused"] = dict(res["unused"]); res["control"] = dict(res["control"]); res["per size"] = {k: dict(v) for k, v in res["per size"].items()}
json.dump(res, open(OUTF, "w"), indent=1)
print(json.dumps({k: v for k, v in res.items() if k not in ("vs sdpold, same site and seed", "unused fail examples")}, indent=1)[:6000])
