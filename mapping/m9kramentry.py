#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#106, RAM (in development, C10LP_RAM106=1): the switches into the block that only a RAM uses, and what a 512x9 RAM may use at each position.

  m9kramentry.py CANDIDATES.json.gz [...] [--switches STRICT_SWITCHES.json]
     -> out/entry106ram_codes.json, out/entry106ram_keys.json, docs/goal_d/existence_m9kram.json.gz, out/m9kram_strict.json

The candidates: benny, results/bench/ram-in/ (x13_entry_candidates_c5, x25_entry, x13_out, x25_out), held to the ROM entry's rules (entrym9k.why_not).  Every code into a wire or a
line is checked against the released table (mapping/wireblock.py), which replaces the files' "ROM-window check": that one compared with codes
nobody had vetted.  A switch out for that reason only is judged again; one whose wire has no released input is listed under "alone".  Only switches into the
block's lines, from a line to the write enable, and out of the read port's buffers are taken; one the ROM entry already has must have the same code.  A line may carry the write enable at a position only if its
switch into the block's control input passed there, too, with the code the assembler writes (out/m9kram_ports.json: the line's two cells and
the one that selects the write enable).  Per position:
  lines   {line: [wires that may drive it]}, wires reachable from an LE output over certified switches
  pins    {A0..A8 write address, B0..B8 read address, D0..D8 data, WE: [lines]}
  outputs {data bit: [buffer, [wires or LAB lines]]}: the read port's buffers, m9kblock.FIRST_BUFFER
  near, from, drive   as in out/m9k_strict.json (mapping/m9ksites.py)
  ready   every pin can have a line of its own at the same time, and every data bit has a way out, and the position is ready for a ROM (clock)"""
import collections
import gzip
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping", "nextpnr")]
OUT = os.path.join(HERE, "out")
LINE = re.compile(r"((?:R4|C4)_X\d+_Y\d+_N0_I\d+)->LOCAL_INTERCONNECT_(X(?:13|25)_Y\d+)_N0_I(\d+)$")
OUTS = re.compile(r"M4K_BUFFER_(X(?:13|25)_Y\d+)_N0_I(\d+)->(?:(?:R4|C4)_X\d+_Y\d+|LOCAL_INTERCONNECT_X(?!13_|25_)\d+_Y\d+)_N0_I\d+$")
WE = re.compile(r"LOCAL_INTERCONNECT_(X(?:13|25)_Y\d+)_N0_I(\d+)->M4K_LEFT_CONTROL_INPUT_\1_N0_I11$")


def main() -> int:
    os.environ["C10LP_GOALD"], os.environ["C10LP_ENTRY106"] = "1", "0"          # the codes without either entry
    import entrym9k
    import m9kblock
    import m9ksites as MS
    import switchmodel
    import wireblock
    a, table = sys.argv[1:], os.path.join(OUT, "strict_switches_goald.json")
    if "--switches" in a:
        i = a.index("--switches")
        table = a[i + 1]
        del a[i:i + 2]
    load = lambda f: json.load(open(os.path.join(OUT, f)))  # noqa: E731
    model, ports, rom, romsites = switchmodel.Model(), load("m9kram_ports.json"), load("entry106_codes.json"), load("m9k_strict.json")["sites"]
    WIDTH = 1 + max(int(p[1:]) for p in ports["ports"] if p[0] == "D")            # 9, or 36 with the wide pins in the table
    take, left, we, alone = {}, collections.Counter(), collections.defaultdict(set), []
    released = [tuple(h.split("->")) for h in json.load(open(table)) if "->" in h]
    blocks = wireblock.Blocks({(u, v): rom.get(f"{u}->{v}") or model.bits(u, v) for u, v in released if wireblock.WIRE.match(v)})
    norm = lambda c: sorted(map(tuple, c))  # noqa: E731
    for h, e in (x for f in a for x in json.load(gzip.open(f, "rt"))["hops"].items()):
        m, w, q = LINE.match(h), WE.match(h), OUTS.match(h)
        if e.get("verdict") == "out" and str(e.get("reason")).startswith("ROM-window check") \
                and all(x["result"] == "contradicted" for x in e.get("claims by other hops' measured codes") or []):
            e = {**e, "verdict": "in"}                   # every other condition is tested again below
        r = "another control input or output" if not (m or w or q and m9kblock.data_bit("ram", int(q[2])) < WIDTH) else entrym9k.why_not(h, e, model)
        if not r and h in rom and norm(rom[h]) != norm(e["class code"]):
            raise SystemExit(f"{h}: another code than in the ROM entry")
        if not r and w:
            code = ports["ports"]["WE"].get(w[2])
            if code is None:
                r = "write enable: the line's own code is one cell, part of other lines' codes"
            elif norm(m9kblock.cell(w[1], tuple(c)) for c in code + ports["write enable"]) != norm(e["class code"]):
                raise SystemExit(f"{h}: another code than out/m9kram_ports.json has")
        if not r and not w:
            ok, how = blocks.check(*h.split("->"), e["class code"])
            if not ok:
                r = how
            elif how == wireblock.ALONE and h not in rom:
                alone.append(h)
        if r:
            left[r] += 1
        elif w:
            we[w[1]].add(int(w[2]))
            take[h] = {"cells": sorted(map(list, e["class code"])), "held-out uses": e["uses (measurement, holdout) in these builds"][1]}
        elif h in rom:
            left["already in the ROM entry"] += 1
        else:
            take[h] = {"cells": sorted(map(list, e["class code"])), "held-out uses": e["uses (measurement, holdout) in these builds"][1]}
    rom = {h for h in rom if not h.startswith("_")}
    entry, switches = rom | set(take), {h for h in json.load(open(table)) if "->" in h}
    src, dst = MS.reach(switches, entry)
    fw, les, outs = collections.defaultdict(list), MS.line_les(load("limux_dw.json")), collections.defaultdict(lambda: collections.defaultdict(list))
    for h in switches - entry:
        fw[h.split("->")[0]].append(h.split("->")[1])
    for h in sorted(entry):
        if (m := OUTS.match(h)) and m9kblock.data_bit("ram", int(m[2])) < WIDTH and ((v := h.split("->")[1]) in dst or v.startswith("LOCAL_")):
            outs[m[1]][m9kblock.data_bit("ram", int(m[2]))].append(v)
    bw, lines = collections.defaultdict(list), collections.defaultdict(lambda: collections.defaultdict(list))
    for h in switches - entry:
        bw[h.split("->")[1]].append(h.split("->")[0])
    for h in sorted(entry):
        if (m := LINE.match(h)) and m[1] in src:
            lines[m[2]][int(m[3])].append(m[1])
    sites = {}
    for s in sorted(we, key=lambda s: tuple(map(int, re.findall(r"\d+", s)))):
        pins = {p: sorted(int(ln) for ln in c if int(ln) in lines[s] and (p != "WE" or int(ln) in we[s])) for p, c in ports["ports"].items()}
        from_ = {p: MS.les_reaching(bw, [u for ln in c for u in lines[s][ln]]) for p, c in pins.items()}
        drive = MS.les_reaching(bw, [u for p, c in pins.items() if not from_[p] for ln in c for u in lines[s][ln]], 999, 99999)
        narrow = {p: c for p, c in pins.items() if p[0] != "D" or int(p[1:]) < 9}
        # #96: the widest RAM of up to 256 words (256x36, address pins 1-8) whose pins get a line each and whose read data all have a way out
        wide = max((w for w in range(10, WIDTH + 1) if all(outs[s][k] for k in range(w))
                    and MS.match({p: c for p, c in pins.items() if p not in ("A0", "B0") and (p[0] != "D" or int(p[1:]) < w)})), default=9)
        pins = {p: c for p, c in pins.items() if p[0] != "D" or int(p[1:]) < max(wide, 9)}
        missing = ([] if MS.match(narrow) else ["pins"]) + ([] if romsites.get(s, {}).get("ready") else ["not a ROM position"]) \
            + [f"q{k}" for k in range(9) if not outs[s][k]]
        near = {k: MS.labs_reached(fw, outs[s][k], les=les) for k in range(wide) if outs[s][k]}
        sites[s] = {"ready": not missing, "missing": missing, "pins": pins, "lines": {ln: lines[s][ln] for ln in sorted({x for c in pins.values() for x in c})},
                    "wide": wide, "outputs": {k: [m9kblock.buffer_of("ram", k), outs[s][k]] for k in range(wide)}, "near": {k: n for k, n in near.items() if n},
                    "from": {p: n for p, n in from_.items() if n}, "drive": drive or []}
    if not take or not sites:
        raise SystemExit(f"m9kramentry: {len(take)} switches, {len(sites)} positions with a write enable; left out: {dict(left.most_common())}")
    # only at the positions where a RAM can be built: elsewhere no design could show a switch right or wrong (Kepler, 1 Jan)
    at = lambda h: (LINE.match(h) or WE.match(h) or OUTS.match(h))  # noqa: E731
    where = lambda h: next(g for g in at(h).groups() if re.fullmatch(r"X\d+_Y\d+", g))  # noqa: E731
    n = len(take)
    take = {h: t for h, t in take.items() if sites.get(where(h), {}).get("ready")}
    alone = [h for h in alone if h in take]
    print(f"{n - len(take)} switches left out: no RAM can be built at their position; {len(take)} stay")
    about = "#106: RAM in the M9K blocks (in development, C10LP_RAM106=1): mapping/m9kramentry.py"
    json.dump({"_about": about, **{h: t["cells"] for h, t in sorted(take.items())}}, open(os.path.join(OUT, "entry106ram_codes.json"), "w"), indent=0)
    json.dump({"_about": about, "keys": {}, "heldout": dict(sorted(take.items())), "alone": sorted(alone)}, open(os.path.join(OUT, "entry106ram_keys.json"), "w"), indent=0)
    json.dump({"_about": about, "sites": sites}, open(os.path.join(OUT, "m9kram_strict.json"), "w"), indent=0)
    with gzip.GzipFile(os.path.join(HERE, "docs", "goal_d", "existence_m9kram.json.gz"), "wb", mtime=0) as f:
        f.write(json.dumps({"_what": "Switches into the M9Ks' lines routed by Quartus in >= 10 measurement and >= 10 held-out RAM builds (#106; benny, "
                                     "results/bench/ram-in)", "exists": sorted(take), "refused": {}}).encode())
    print(f"{len(take)} switches taken, {len(alone)} of them into a wire with no released input; left out: {dict(left.most_common())}")
    for s, x in sites.items():
        print(s, "ready" if x["ready"] else f"not ready ({', '.join(x['missing'])})", "fewest lines:", sorted((len(c), p) for p, c in x["pins"].items())[:4], "through a LUT:", sorted(x["from"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
