#!/usr/bin/env python3
"""rw106-run/wa.py OUT.json (in c10lp-rw106): part A of the wide-RAM reading (#96/#106): per size and build, from
  the fitter report: RAM summary rows (mode, port A / B depth x width), M9Ks, memory bits;
  the RCF: block atoms (names), the positions their port routes end at, which ports are routed (PORTAADDR / PORTBADDR indices,
    PORTADATAIN count, PORTAWE), the read-data nets and the M4K_BUFFER node each starts from;
  lib/m9kblock.read(ram=True) at each position: layout, mode, clock, config-bit problems.
Counts and names only."""
import os, sys, re, json, glob, collections
C = "/home/kalle/claude-c10lp-workdir/c10lp-rw106"; os.chdir(C); sys.path[:0] = [C + "/lib"]
import m9kblock as B
BD = C + "/out/builds/"


def name(design, site, seed):
    return glob.glob(BD + f"c10_016__ramw{design}{site}{seed}_X0Y0N0__vidor.rcfroutes.json")[0][:-len(".rcfroutes.json")]


def fit(p):
    """the Fitter RAM Summary rows (by column name), M9Ks used, memory bits"""
    t = open(p + ".fit.rpt", errors="replace").read()
    k = t.find("; Fitter RAM Summary"); rows = []
    if k >= 0:
        blk = t[k:t.find("\n\n", k)].splitlines()
        hdr = next(l for l in blk if l.startswith("; Name"))
        cols = [c.strip() for c in hdr.strip("; ").split(";")]
        for l in blk:
            f = [c.strip() for c in l.strip().strip(";").split(";")]
            if len(f) == len(cols) and f[1] == "M9K":
                r = dict(zip(cols, f))
                rows.append({"name": r["Name"], "mode": r["Mode"], "A": f"{r['Port A Depth']}x{r['Port A Width']}", "B": f"{r['Port B Depth']}x{r['Port B Width']}",
                             "implementation A": f"{r['Implementation Port A Depth']}x{r['Implementation Port A Width']}",
                             "implementation B": f"{r['Implementation Port B Depth']}x{r['Implementation Port B Width']}",
                             "M9Ks": r["M9Ks"], "mixed RDW": r["Mixed Width RDW Mode"], "location": r["Location"]})
    m9k = re.search(r"^; M9Ks\s*;\s*(\d+)", t, re.M)
    bits = re.search(r"^; Total memory bits\s*;\s*([\d,]+)", t, re.M)
    return {"rows": rows, "M9Ks": int(m9k[1]) if m9k else None, "memory bits": int(bits[1].replace(",", "")) if bits else None}


def rcf(p):
    nets = json.load(open(p + ".rcfroutes.json"))["nets"]
    atoms, pos, ports, bufs = set(), collections.Counter(), collections.Counter(), {}
    for sig, bl in nets.items():
        for x in bl:
            dp = x["dest"][1] or ""
            if dp.startswith("PORT"):
                atoms.add(re.sub(r"\[\d+\]$", "[k]", x["dest"][0] or "")); ports[dp if "ADDR" in dp else dp.split("[")[0]] += 1
                if x["path"]:
                    m = re.search(r"_(X\d+_Y\d+)_N0", x["path"][-1]); pos[m[1]] += 1
            if x["path"] and x["path"][0].startswith("M4K_BUFFER"):
                m = re.search(r"\[(\d+)\]$", sig)
                bufs[(re.sub(r"\[\d+\]$", "", sig), int(m[1]) if m else None)] = x["path"][0]
    return atoms, pos, ports, bufs


SIZES = [(9, 256), (10, 256), (16, 256), (18, 256), (18, 32), (20, 256), (32, 256), (36, 256), (32, 32), (36, 32), (32, 16)]
res = {}
for w, d in SIZES + [("2r", None)]:
    key = f"{w}x{d}" if d else "32x32 two reads"
    des = f"{w}x{d}_p" if d else "32x32_2r"
    agg = collections.defaultdict(collections.Counter)
    for site in ("X13_Y9", "X25_Y10"):
        for seed in (9200, 9201, 9202):
            p = name(des, site, seed)
            f = fit(p); atoms, pos, ports, bufs = rcf(p)
            agg["fitter"][json.dumps(f)] += 1
            agg["atoms"][json.dumps(sorted(atoms))] += 1
            agg["positions of port routes (relative: same / other than the site)"][json.dumps({("site" if k == site else k): v for k, v in sorted(pos.items())})] += 1
            agg["ports routed"][json.dumps(dict(sorted(ports.items())))] += 1
            # read-data buffer index per bit: I(n) - bit
            bi = collections.Counter()
            for (sig, k), node in bufs.items():
                m = re.search(r"M4K_BUFFER_(X\d+_Y\d+)_N0_I(\d+)", node)
                bi[(sig, "site" if m[1] == site else m[1], int(m[2]) - (k or 0))] += 1
            agg["read buffers: (net, position, buffer index minus bit) -> bits"][json.dumps(sorted([list(k) + [v] for k, v in bi.items()]))] += 1
            for ps in pos:
                rb = open(p + ".rbf", "rb").read()
                r = B.read(rb, ps, ram=True)
                agg["m9kblock.read"][json.dumps({"at": "site" if ps == site else ps, "layout": r["layout"], "mode": r["mode"], "clock": r["clock"],
                                                 "config-bit problems": sum("config bit" in x for x in r["problems"]),
                                                 "other problems": sorted({re.sub(r"\d+", "n", x)[:60] for x in r["problems"] if "config bit" not in x})})] += 1
    res[key] = {k: [[json.loads(a), n] for a, n in v.most_common()] for k, v in agg.items()}
json.dump(res, open(sys.argv[1], "w"), indent=1)
for k, v in res.items():
    print("==", k)
    for kk, vv in v.items():
        print("  ", kk, ":", json.dumps(vv)[:400])
