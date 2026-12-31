#!/usr/bin/env python3
"""#74 gate condition 3 (Kepler #74 comment 8248647532; Tycho 31 Dec): completeness check of one-cell codes. Local on
benny; only names and counts leave it.

For each switch (u->v) with code {c}: is any OTHER bit of the file set in every use of the switch and in none of the
builds where v is untouched (amended definition: no routed hop ends at v and no routed path starts at v)?  That would be a
cell lost in the measurement.  Near misses: >= 99% of uses and <= 1% of untouched builds.
List and codes: 0aa0f1a (codes.json); switches: class b with a one-cell code (b_onecell.json), plus controls: class-a
two-cell codes with one cell dropped (the check must find the dropped cell).

Pass 0 (whole corpus): per bit, the number of builds that set it (N); per switch, its uses; per destination, touched builds.
Pass 1 (per switch, up to S sampled uses): candidates = bits set in >= 80% of the sample, with N >= 0.99 * uses and
         N <= touched(v) + 0.01 * untouched(v).  A bit set in every use is in every sample, and a bit set in no untouched
         build has N <= touched(v): exact hits can't be missed. A near miss (>= 99% of uses) falls below 80% of a 30-use
         sample with probability < 1e-9.
Pass 2 (whole corpus): exact counts of every candidate over the uses and the untouched builds.

  complete.py OUTDIR WORKERS [N_SWITCHES]  -> OUTDIR/complete_raw.json
"""
import json, os, sys, random, collections
from multiprocessing import Pool
import numpy as np
W = "/home/kalle/claude-c10lp-workdir"; C = W + "/c10lp/out/fuzz_corpus"; D = os.path.dirname(os.path.abspath(__file__))
NB = 510856; NBIT = NB * 8; S = 30
CODES = json.load(open(os.path.join(D, "codes.json")))
TARGET = json.load(open(os.path.join(D, "b_onecell.json")))
CTRL = json.load(open(os.path.join(D, "complete_controls.json")))        # {switch#drop: {"code": [cell], "dropped": cell}}
LIM = int(sys.argv[3]) if len(sys.argv) > 3 else None
if LIM:
    TARGET = TARGET[:LIM]
SW = {p: [tuple(c) for c in CODES[p]] for p in TARGET}
SW.update({k: [tuple(x["code"])] for k, x in CTRL.items()})
HOP = collections.defaultdict(list)
for k in SW:
    HOP[k.split("#")[0]].append(k)
DEST = {k: k.split("#")[0].partition("->")[2] for k in SW}
DESTS = set(DEST.values())
bitidx = lambda c: (32 + c[0] * 255 + c[1]) * 8 + c[2]          # unpackbits(bitorder="little") index of a cell


def record(nm):
    rj = json.load(open(f"{C}/{nm}.route.json"))
    hops, touched = set(), set()
    for pth in rj.get("paths", {}).values():
        ns = [x[0] for x in pth if isinstance(x, list) and x and isinstance(x[0], str)]
        if ns:
            touched.add(ns[0])
        for a, b in zip(ns, ns[1:]):
            hops.add(f"{a}->{b}"); touched.add(b)
    return hops, touched & DESTS


def pass0(items):
    N = np.zeros(NBIT, np.int32); uses = collections.defaultdict(list); tch = collections.Counter(); n = 0
    for ix, nm in items:
        try:
            hops, t = record(nm); b = np.frombuffer(open(f"{C}/{nm}.rbf", "rb").read(), np.uint8)
        except (OSError, ValueError):
            continue
        if len(b) != NB:
            continue
        n += 1; N += np.unpackbits(b, bitorder="little")
        for h in hops:
            for k in HOP.get(h, ()):
                uses[k].append(ix)
        for d in t:
            tch[d] += 1
    return n, N, dict(uses), tch


def pass1(job):
    k, sample, lo, hi = job                     # lo/hi: allowed N range (numpy masks are built here from the shared N)
    cnt = np.zeros(NBIT, np.int16)
    for ix in sample:
        nm = NAMES[ix]
        cnt += np.unpackbits(np.frombuffer(open(f"{C}/{nm}.rbf", "rb").read(), np.uint8), bitorder="little")
    ok = (cnt >= int(np.ceil(0.8 * len(sample)))) & (NG >= lo) & (NG <= hi)
    for c in SW[k]:
        ok[bitidx(c)] = False
    return k, np.nonzero(ok)[0].astype(np.int64)


def init1(path, names):
    global NG, NAMES
    NG = np.load(path); NAMES = names


def pass2(names):
    su = np.zeros(len(ALL), np.int32); st = np.zeros(len(ALL), np.int32)
    nu = np.zeros(len(KEYS), np.int32); nt = np.zeros(len(KEYS), np.int32)
    for nm in names:
        try:
            hops, t = record(nm); b = np.frombuffer(open(f"{C}/{nm}.rbf", "rb").read(), np.uint8)
        except (OSError, ValueError):
            continue
        if len(b) != NB:
            continue
        vals = np.unpackbits(b, bitorder="little")[ALL]
        used = np.zeros(len(KEYS), bool)
        for h in hops:
            for k in HOP.get(h, ()):
                if k in KI:
                    used[KI[k]] = True
        tm = np.zeros(len(DLIST), bool)
        for d in t:
            tm[DIDX[d]] = True
        unt = ~tm[KDEST] & ~used
        nu += used; nt += unt
        su += vals * used[SEG]; st += vals * unt[SEG]
    return su, st, nu, nt


def init2(path):
    global ALL, SEG, KEYS, KI, DLIST, DIDX, KDEST
    cand = json.load(open(path)); KEYS = sorted(cand); KI = {k: i for i, k in enumerate(KEYS)}
    ALL = np.array([i for k in KEYS for i in cand[k]], np.int64)
    SEG = np.array([KI[k] for k in KEYS for _ in cand[k]], np.int64)
    DLIST = sorted(DESTS); DIDX = {d: i for i, d in enumerate(DLIST)}
    KDEST = np.array([DIDX[DEST[k]] for k in KEYS], np.int64)


if __name__ == "__main__":
    out = sys.argv[1]; w = int(sys.argv[2]); os.makedirs(out, exist_ok=True)
    names = sorted(e.name[:-11] for e in os.scandir(C) if e.name.endswith(".route.json"))
    items = list(enumerate(names)); chunks0 = [items[i::w * 8] for i in range(w * 8)]
    chunks = [names[i::w * 8] for i in range(w * 8)]
    n = 0; N = np.zeros(NBIT, np.int64); uses = collections.defaultdict(list); tch = collections.Counter()
    with Pool(w) as p:
        for a, b, u, t in p.imap_unordered(pass0, chunks0):
            n += a; N += b; tch += t
            for k, v in u.items():
                uses[k] += v
    np.save(os.path.join(out, "N.npy"), N.astype(np.int32))
    print("pass 0:", n, "builds", flush=True)
    rnd = random.Random(74); jobs = []; info = {}
    for k in SW:
        u = sorted(uses.get(k, [])); nt = n - tch[DEST[k]]
        info[k] = {"uses": len(u), "untouched": nt}
        if len(u) < 10 or nt < 10:
            continue
        jobs.append((k, rnd.sample(u, min(S, len(u))), int(np.ceil(0.99 * len(u))), tch[DEST[k]] + int(0.01 * nt)))
    cand = {}
    with Pool(w, initializer=init1, initargs=(os.path.join(out, "N.npy"), names)) as p:
        for k, idx in p.imap_unordered(pass1, jobs, chunksize=4):
            cand[k] = idx.tolist()
    json.dump(cand, open(os.path.join(out, "cand.json"), "w"))
    print("pass 1:", len(cand), "switches,", sum(map(len, cand.values())), "candidate bits", flush=True)
    init2(os.path.join(out, "cand.json")); tot = None
    with Pool(w, initializer=init2, initargs=(os.path.join(out, "cand.json"),)) as p:
        for r in p.imap_unordered(pass2, chunks):
            tot = list(r) if tot is None else [a + b for a, b in zip(tot, r)]
    SU, STT, NU, NT = tot
    su = {k: SU[SEG == KI[k]] for k in KEYS}; st = {k: STT[SEG == KI[k]] for k in KEYS}
    nu = {k: int(NU[KI[k]]) for k in KEYS}; ntt = {k: int(NT[KI[k]]) for k in KEYS}
    cell = lambda i: [int((i // 8 - 32) // 255), int((i // 8 - 32) % 255), int(i % 8)]
    res = {}
    for k in SW:
        r = dict(info[k]); r["code"] = [list(c) for c in SW[k]]
        if k in cand:
            assert nu[k] == r["uses"] and ntt[k] == r["untouched"], k
            r["bits"] = [{"cell": cell(i), "set in uses": int(a), "set in untouched": int(b)}
                         for i, a, b in zip(cand[k], su[k], st[k]) if a >= 0.99 * r["uses"] and b <= 0.01 * r["untouched"]]
        else:
            r["too few to judge"] = True
        res[k] = r
    json.dump({"builds": n, "sample": S, "res": res}, open(os.path.join(out, "complete_raw.json"), "w"))
    print("done:", len(res), "switches")
