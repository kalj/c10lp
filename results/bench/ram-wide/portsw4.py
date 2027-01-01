#!/usr/bin/env python3
"""rw106-run/portsw4.py (portsw.py + one change, 1 Jan: in a build that leaves read bits unread, Quartus removes those columns and
packs the rest down, so data atom q_b[k] sits on physical pin D(k - unread bits below k): 665 of the 675 uses where the 512x9 code was clear;
in builds reading all 36 bits the 512x9 codes are right in 10,796 of 10,796. The pins are renamed so before learning.)
(portsw.py: OUT.json (in c10lp-rw106): ram-wide part 2, the input pin codes (pin, line) of the 36x256 rampw builds, by
mapping/m9kramports.py's rule unchanged: a use = one pin of one build with the line that drives it (RCF); code of (pin, line) = the cells set in
every even-seed use, less those set in more than 80 % of all builds (the write enable's pair: less those set in all); needs >= 8 uses at >= 3
positions. Tested on the odd seeds: right (code set, no other whole code of the pin set) / wrong (not set) / double; control: each odd use
given another line's code of the pin (must fail). A "whole" code has 2 cells beyond what all lines share.
Pins by physical name: Quartus's PORTAADDR[k] / PORTBADDR[k] of a 256-deep port are A(k+1) / B(k+1) (part 1); data atom q_b[k] is Dk.
Control against out/m9kram_ports.json (512x9 builds): for every (pin, line) in both, the same cells?
OUT.json (local only, cells): {"ports": {pin: {line: cells}}, "write enable": ...}; the printout has counts only."""
import os, sys, re, json, glob, collections
C = "/home/kalle/claude-c10lp-workdir/c10lp-rw106"; os.chdir(C); sys.path[:0] = [C + "/lib", C + "/mapping", C + "/flow"]
import m9kramports as MP

recs = []
for half in ("wA", "wB"):
    for f in sorted(glob.glob(f"/home/kalle/claude-c10lp-workdir/rw106-run/routes/{half}/*.route.json")):
        d = json.load(open(f)); site, seed = d["design"].split(":")[2], int(d["design"].split(":")[3])
        p = f"{C}/out/builds/{d['build']}.rbf"
        u = {}
        for port, line in MP.uses(p).items():
            m = re.fullmatch(r"([AB])(\d+)", port)
            if m:
                u[f"{m[1]}{int(m[2]) + 1}"] = line
            elif port.startswith("D"):
                k = int(port[1:]); u[f"D{k - sum(1 for x in d.get('unread', []) if x < k)}"] = line
            else:
                u[port] = line
        recs.append(("w36", site, seed, MP.cells(open(p, "rb").read(), site), u))
print(len(recs), "builds", flush=True)
cnt = collections.Counter(c for r in recs for c in r[3])
always = frozenset.intersection(*(r[3] for r in recs))
most = frozenset(c for c, n in cnt.items() if n > 0.8 * len(recs))
by = collections.defaultdict(list)
for r in recs:
    if r[2] % 2 == 0:
        for port, line in r[4].items():
            by[port, line].append(r)
code = {}
for k, rs in by.items():
    if len(rs) >= 8 and len({r[1] for r in rs}) >= 3:
        code[k] = frozenset.intersection(*(r[3] - (always if k[0] == "WE" else most) for r in rs))
ports = collections.defaultdict(dict)
for (port, line), c in code.items():
    ports[port][line] = c
whole = lambda c: len(c - most) == 2  # noqa: E731   # as m9kramports: 2 cells beyond what most builds share (one mode here)
tab, ctl, odd = collections.defaultdict(collections.Counter), collections.Counter(), collections.Counter()
for r in recs:
    if r[2] % 2:
        for port, line in r[4].items():
            kind = "WE" if port == "WE" else ("D0-8" if port[0] == "D" and int(port[1:]) < 9 else "D9-35" if port[0] == "D" else port[0])
            c = ports[port].get(line)
            if not c:
                tab[kind]["no code"] += 1; continue
            if not whole(c):
                tab[kind][f"{len(c - most)} cells"] += 1; continue
            other = [x for x, y in ports[port].items() if x != line and whole(y) and y <= r[3]]
            tab[kind]["wrong" if not c <= r[3] else "double" if other else "right"] += 1
            if other or not c <= r[3]:
                odd[kind, "wrong" if not c <= r[3] else "double"] += 1
            far = [y for x, y in sorted(ports[port].items()) if x != line and whole(y)]
            if far:
                ctl[kind, "passes" if far[r[2] % len(far)] <= r[3] else "fails"] += 1
print(len(code), "pin / line pairs with a code;", "whole:", sum(whole(c) for c in code.values()))
print("lines with a whole code per pin:", {p: sum(whole(c) for c in ports[p].values()) for p in sorted(ports, key=lambda p: (p[0], int(p[1:]) if p[1:].isdigit() else 0))})
for k, v in sorted(tab.items()):
    print(f"  held out, {k}: {dict(v)}")
print("  control, another line's code:", dict(ctl))
old = json.load(open("out/m9kram_ports.json"))["ports"]
cmp = collections.Counter()
for p, ls in old.items():
    for ln, c in ls.items():
        if ln in ports.get(p, {}):
            cmp[(p[0], "same" if frozenset(map(tuple, c)) == ports[p][ln] else "DIFFERENT")] += 1
print("  against m9kram_ports.json (512x9 builds):", dict(cmp))
json.dump({"about": "rw106-run/portsw.py, local only (cells)", "ports": {p: {ln: sorted(c) for ln, c in sorted(v.items())} for p, v in ports.items()},
           "held": {f"{k}": dict(v) for k, v in tab.items()}, "control": {f"{k}": v for k, v in ctl.items()}, "against 512x9": {f"{k}": v for k, v in cmp.items()}},
          open(sys.argv[1], "w"), indent=0)
