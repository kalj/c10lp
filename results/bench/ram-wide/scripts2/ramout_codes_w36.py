"""ram106-run/ramout_codes.py (copy of mapping/m9kcodes.py at ae005aa: .rbf from several M9KC_WORK dirs; hops from M4K_BUFFER I18..I26 only).
# (_w36: ram-wide part 2, 1 Jan: the w6 copy with all read data M4K_BUFFER I0..I35, since the 36x256 builds use them all; paths -> rw106-run/chain/o36)
mapping/m9kcodes.py: F2 step 1 (#106): block-route codes from an M9K route corpus (mapping/m9kroutes*.py), measured
inside the destination's driver-mux window (the cells the model's codes for the destination's other sources use, +-2
frames / bytes): per block hop, the cells set in every build that uses it, minus those set in builds where the
destination is undriven. Local; only the codes (cell lists) and counts leave.
  M9KC_ROUTES=dir(s, ':'-separated) M9KC_WORK=work dir with the .rbf  M9KC_OUT=codes.json  python3 mapping/m9kcodes.py"""
import json, glob, os, sys, collections, gzip
import numpy as np
HERE = "/home/kalle/claude-c10lp-workdir/c10lp-ram106"; os.chdir(HERE)   # ramout: run in the research/106-ram worktree
sys.path[:0] = ["lib", "flow", "mapping"]; os.environ["C10LP_GOALD"] = "1"
import switchmodel as S
m = S.Model()
RS = os.environ["M9KC_WORK"].split(":"); R = RS[0]; DS = os.environ.get("M9KC_ROUTES", "out/m9kroutes").split(":")
routed = json.load(gzip.open("out/exists_hops.json.gz", "rt"))["routed"]
srcs = collections.defaultdict(list)
for h in routed:
    u, v = h.split("->"); srcs[v].append(u)
win = {}
# ramout (1 Jan): destinations with no known source in exists_hops (R4 wires three columns left of the block, driven only by
# the block here) take their window from the ROM entry's measured output codes into wires of the same kind, column and row
# (m9kh-run/m9k_codes_out_own.json.gz); marked in the output as "window": "ROM codes into the same wire kind/column/row: frames +-2, all bytes"
import re as _re
ROMC = collections.defaultdict(list)
for _h, _v in json.load(gzip.open("/home/kalle/claude-c10lp-workdir/m9kh-run/m9k_codes_out_own.json.gz", "rt")).items():
    ROMC[_re.match(r"(\w+?_X\d+_Y\d+)_", _h.split("->")[1])[1]] += [tuple(c[:3]) for c in _v["cells"]]
FALLBACK = set()
def window(v):
    if v not in win:
        cells = [c for u in srcs.get(v, [])[:40] for c in (m.bits(u, v) or [])]
        if not cells:
            cells = ROMC.get(_re.match(r"(\w+?_X\d+_Y\d+)_", v)[1], [])
            if cells: FALLBACK.add(v)
        if not cells: win[v] = None
        else:
            fs = [c[0] for c in cells]; bs = [(c[1], c[2]) for c in cells]
            win[v] = (min(fs) - 2, max(fs) + 2, {c[1] for c in cells} | {c[1] + d for c in cells for d in (-2, -1, 1, 2)})
            if v in FALLBACK:   # ROM cells of the same wire row: their frames +-2, all bytes (a RAM buffer's R4 driver sits at other bytes)
                win[v] = (min(fs) - 2, max(fs) + 2, set(range(0, 253)))
    return win[v]
base = open("out/lo_quartus_0000.rbf", "rb").read(); BASE = np.frombuffer(base, np.uint8)
builds = []; bsite = []
for f in sorted(g for D in DS for g in glob.glob(D + "/*.route.json")):
    d = json.load(open(f)); _, l, s, r = d["design"].split(":")[:4]
    if "build" in d:
        rb = next((p for p in (os.path.join(r_, d["build"] + ".rbf") for r_ in RS) if os.path.exists(p)), "")   # ramout: .rbf in any of the M9KC_WORK dirs
    elif "pins" in d:
        # m9kroutes2.py records: "job" has ':' and ',' replaced, so it is not the build's name; the .rbf is named after
        # xdev's Job name, which keeps the pin set as is. No fallback to the fixed-pin build: at the pilot's sites that
        # is another build (same design, pins "vidor")
        rb = os.path.join(R, f"c10_016__rom2-{l}-{s}-{r}__{d['pins']}.rbf")
    else:
        rb = os.path.join(R, d["job"] + ".rbf") if "job" in d else ""
        if not os.path.exists(rb): rb = os.path.join(R, f"c10_016__rom2-{l}-{s}-{r}__vidor.rbf")
    if not os.path.exists(rb): print("no .rbf:", rb, file=sys.stderr); continue
    hops, dsts = set(), set()
    for p in d["paths"].values():
        ns = [n[0] for n in p]
        for a, b in zip(ns, ns[1:]): hops.add(f"{a}->{b}"); dsts.add(b)
    builds.append((hops, dsts, np.frombuffer(open(rb, "rb").read(), np.uint8)))
    bsite.append(s)
_WIDX = {}
def widx(w):
    """The window's byte offsets in the file (frames f0..f1 x the window's bytes in 0..254), cached per window.
    (numpy, 30 Dec: same cells as the per-bit loop it replaces; docs/PERFORMANCE.md)"""
    k = (w[0], w[1], tuple(sorted(w[2])))
    if k not in _WIDX:
        bs = np.array([i for i in sorted(w[2]) if 0 <= i < 255], dtype=np.int64)
        fr = np.arange(w[0], w[1] + 1, dtype=np.int64)
        _WIDX[k] = (32 + fr[:, None] * 255 + bs[None, :]).ravel(), fr, bs
    return _WIDX[k]
def cells_of(byts, w):
    """Set bits of a window's byte vector (already masked against the baseline) as (frame, byte, plane) cells."""
    off, fr, bs = widx(w)
    out = []
    for j in np.nonzero(byts)[0]:
        x = int(byts[j]); f = int(fr[j // len(bs)]); i = int(bs[j % len(bs)])
        out += [(f, i, p_) for p_ in range(8) if x >> p_ & 1]
    return set(out)
def site_of(h):
    return bsite[use[h][0]]
def undriven(v, site):
    """Up to 300 builds where v is undriven, the hop's own site first (as m9kcodes_in.py): bits constant at a site
    (its ROM, its output muxes) are then subtracted too. (30 Dec: with builds from anywhere, a same-site fake hop kept
    3-4 cells in 3 of 5 controls on zen's 1,176-build corpus.)"""
    same = [i for i, (hh, dd, b) in enumerate(builds) if v not in dd and bsite[i] == site]
    rest = [i for i, (hh, dd, b) in enumerate(builds) if v not in dd and bsite[i] != site]
    return (same + rest)[:300]
def measure(idx_use, idx_und, w):
    """Bitwise: AND over the builds that use the hop, minus OR over (up to 300) builds where the destination is
    undriven, minus the baseline: the same set logic as before, on bytes."""
    off = widx(w)[0]; nb = ~BASE[off]
    inter = np.bitwise_and.reduce(np.stack([builds[i][2][off] for i in idx_use]), axis=0) & nb
    if idx_und:
        inter &= ~np.bitwise_or.reduce(np.stack([builds[i][2][off] for i in idx_und]), axis=0)
    return cells_of(inter, w)
use = collections.defaultdict(list)
for i, (h, _d, _b) in enumerate(builds):
    for x in h:
        if x.startswith("M4K_BUFFER") and 0 <= int(x.split("->")[0].rsplit("_I", 1)[1]) <= 35: use[x].append(i)   # ramout: port B read data I18..I26 (Tycho 1 Jan)
res = {}; nowin = 0
for h, idx in use.items():
    v = h.split("->")[1]; w = window(v)
    if not w: nowin += 1; continue
    und = undriven(v, site_of(h))
    res[h] = {"uses": len(idx), "cells": sorted(measure(idx, und, w)), **({"window": "ROM codes into the same wire kind/column/row: frames +-2, all bytes"} if v in FALLBACK else {})}
print(len(builds), "builds;", len(res), "hops measured;", nowin, "without a window")
c = collections.Counter((min(v["uses"], 10) >= 3, len(v["cells"])) for v in res.values())
print("(>=3 uses, code size):", sorted(c.items())[:20])
json.dump(res, open(os.environ.get("M9KC_OUT", "out/m9kcodes.json"), "w"))
# controls (#106, design of 30 Dec 17:15, after the coordinator's point that a same-site fake hop drawn from ANY
# non-using builds keeps the shared mux bits of the destination when another block output drives it):
#   A "undriven": for 5 real hops with >= 10 uses (seed 106), a fake hop of as many builds drawn from the same-site
#     builds where the destination is UNDRIVEN; those builds are left out of its undriven set, so the test is not
#     trivial. It must come out empty.
#   B "other source": for 5 hops with >= 10 uses and a NON-EMPTY code, the code of the most-used different source into
#     the same destination at the same site with a non-empty code (>= 3 uses). It must differ from the real hop's code.
# Written next to the codes (<M9KC_OUT>_control.json), so the codes file is unchanged.
import random
rnd = random.Random(106); ctl = {}; oth = {}
by_dst = collections.defaultdict(list)
for x in res: by_dst[(x.split("->")[1], site_of(x))].append(x)
for h in rnd.sample(sorted(x for x in res if res[x]["uses"] >= 10), min(5, sum(v["uses"] >= 10 for v in res.values()))):
    v = h.split("->")[1]; w = window(v); site = site_of(h)
    und_all = [i for i, (hh, dd, b) in enumerate(builds) if v not in dd and bsite[i] == site]
    if len(und_all) < 6: continue
    idx = rnd.sample(und_all, min(res[h]["uses"], len(und_all) // 2))
    s_idx = set(idx)
    und = [i for i in undriven(v, site) if i not in s_idx]
    ctl["CONTROL:" + h] = {"uses": len(idx), "cells": sorted(measure(idx, und, w))}
# B (30 Dec): only non-empty codes count (an empty real code is "not measured"): 5 hops with >= 10 uses and a non-empty
# code (seed 106), against the most-used other source into the same destination at the same site with a non-empty code
candsB = sorted(x for x in res if res[x]["uses"] >= 10 and res[x]["cells"])
for h in random.Random(106).sample(candsB, min(5, len(candsB))):
    v = h.split("->")[1]; site = site_of(h)
    o = [x for x in by_dst[(v, site)] if x != h and res[x]["uses"] >= 3 and res[x]["cells"]]
    if o:
        x = max(o, key=lambda k: res[k]["uses"])
        oth["OTHER:" + h] = {"other": x, "uses": res[x]["uses"], "differs": res[x]["cells"] != res[h]["cells"]}
okA = all(not c["cells"] for c in ctl.values()); okB = all(c["differs"] for c in oth.values())
ok = okA and okB
print("control A (undriven fake hop)", "PASS (all empty)" if okA else "FAIL", [len(c["cells"]) for c in ctl.values()],
      "| control B (other source differs)", "PASS" if okB else "FAIL", f"{sum(c['differs'] for c in oth.values())}/{len(oth)}")
json.dump({"control": ctl, "other_source": oth, "control_pass": ok},
          open(os.environ.get("M9KC_OUT", "out/m9kcodes.json").replace(".json", "") + "_control.json", "w"))
