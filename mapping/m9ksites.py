#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#106: what a strict (certifiable) 512x9 ROM may use at each M9K site: one file for the router database and the assembler.

  m9ksites.py PORT_CODES.json[.gz] BUFFERS.json[.gz] [SWITCHES.json]   -> out/m9k_strict.json

Inputs: the M9K entry (out/entry106_codes.json, mapping/entrym9k.py), the address ports' codes (benny, results/m9kroutes/
in_entry/port_codes.json.gz, verdict "in" only), the buffer of each data bit (results/m9kroutes/port/step4b.json.gz) and the
certified switches of the fabric (default out/strict_switches_goald.json).  Per site:
  lines    {line: [wires that may drive it]}    wires reachable from an LE output over certified switches
  ports    {address bit: {line: [[frame, row], ...]}}  the port's cells, relative to the block; one-cell codes (the third line
           group) are left out: reading them back also needs the bank's enable cells to be clear
  outputs  {data bit: [buffer, [wires or LAB lines]]}   wires that reach a LAB over certified switches
  ready    every address bit has a line of its own at the same time, and every data bit an output
The clock isn't here: it comes from the global network through the block's own buffer, which is configuration (m9kblock)."""
import collections
import gzip
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(HERE, "out")
LAYOUT, NA, ND = "9x512", 9, 9
# where Quartus's global clock never comes in through the cell the assembler and the decoder know (benny, 0 of 32 and 0 of 47
# builds; results/m9kroutes/port/strip)
OTHER_CLOCK = ("X13_Y28", "X25_Y1")
_N = re.compile(r"(\w+?)_(X\d+_Y\d+)_N0_I(\d+)$")
BLOCK_COLS = ("X13_", "X25_")


def load(p):
    return json.load(gzip.open(p, "rt") if p.endswith(".gz") else open(p))


def reach(switches, m9):
    """(wires reachable from an LE output, wires from which a LAB's local line is reached), over certified switches; the
    switches at the blocks themselves don't count."""
    fw, bw = collections.defaultdict(list), collections.defaultdict(list)
    for h in switches:
        if h not in m9:
            u, v = h.split("->")
            fw[u].append(v)
            bw[v].append(u)

    def spread(g, start):
        seen, todo = set(start), list(start)
        while todo:
            for n in g.get(todo.pop(), ()):
                if n not in seen:
                    seen.add(n)
                    todo.append(n)
        return seen
    lab = [v for v in bw if v.startswith("LOCAL_INTERCONNECT_") and not v.split("INTERCONNECT_")[1].startswith(BLOCK_COLS)]
    return spread(fw, [u for u in fw if u.startswith("LE_BUFFER_")]), spread(bw, lab)


def line_les(dw) -> dict:
    """{LAB line: the LEs with a LUT input it reaches}, from the LUT-input table (out/limux_dw.json: "LI|line|input|LE parity").  Not
    LE13 / LE15 (nextpnr/region_row.py).  Two lines reach one parity only (14 the even LEs)."""
    at = collections.defaultdict(set)
    for k in dw:
        t, ln, _i, par = k.split("|")
        if t == "LI":
            at[int(ln)] |= {n for n in range(16) if n % 2 == int(par) and n not in (13, 15)}
    return at


def labs_reached(fw, starts, limit=70, close=4, few=6, les=None) -> list | None:
    """None if a signal on these wires can be read in more than `limit` LABs, else the nearest of those LABs [[x, y], ...]: all
    within as few wires as give at least `close` of them.  The same for a signal with a bottleneck: at most `few` new long wires
    in the third step (q4 at X25_Y21: 1, at X13_Y25: 5; no design with a reader further away was routed there, 7 or more elsewhere).
    les (line_les()): a LAB of which these lines reach only some LEs is given as those LEs, [x, y, LE] each (31 Dec: line 14 reaches even
    LEs only, and a reader placed on an odd one can't be routed)."""
    seen, level, labs, near, step = set(starts), list(starts), collections.defaultdict(set), None, 0

    def found():
        full = 14
        return sorted(e for (x, y), n in labs.items() for e in ([[x, y]] if les is None or len(n) == full else [[x, y, k] for k in sorted(n)]))
    while level:
        up = []
        for w in level:
            m = re.match(r"LOCAL_INTERCONNECT_(X\d+_)Y", w)
            if m:
                if m[1] not in BLOCK_COLS:
                    x, y, ln = map(int, re.match(r"LOCAL_INTERCONNECT_X(\d+)_Y(\d+)_N0_I(\d+)", w).groups())
                    n = les.get(ln, set()) if les is not None else set()
                    if n or les is None:                 # a line no LE can read is no way in
                        labs[x, y] |= n
                continue
            for n in fw.get(w, ()):
                if n not in seen:
                    seen.add(n)
                    up.append(n)
        step += 1
        if near is None and len(labs) >= close:
            near = found()
        if step == 3 and near and sum(not w.startswith("LOCAL_") for w in up) <= few:
            return near
        if len(labs) > limit:
            return None
        level = up
    return near or found()


def les_reaching(bw, wires, limit=16, most=40) -> list | None:
    """The LEs [[x, y, LE], ...] whose output reaches one of these wires through at most one other wire, None if they sit in more
    than `limit` LABs or are more than `most` (no need to steer the placer), or there are none."""
    les, level = set(), set(wires)
    for _ in range(2):
        up = {u for w in level for u in bw.get(w, ())}
        for u in up:
            m = re.match(r"LE_BUFFER_X(\d+)_Y(\d+)_N0_I(\d+)$", u)
            if m and int(m[3]) // 2 not in (13, 15):     # LE13 / LE15: carry chains only (nextpnr/region_row.py)
                les.add((int(m[1]), int(m[2]), int(m[3]) // 2))
        level = {u for u in up if not u.startswith("LE_BUFFER_")}
    return sorted(map(list, les)) if les and len({e[:2] for e in les}) <= limit and len(les) <= most else None


def match(want: dict) -> dict | None:
    """A different line for every address bit, or None."""
    at = {}

    def place(p, tried):
        for ln in want[p]:
            if ln not in tried:
                tried.add(ln)
                if ln not in at or place(at[ln], tried):
                    at[ln] = p
                    return True
        return False
    return {p: ln for ln, p in at.items()} if all(place(p, set()) for p in sorted(want, key=lambda p: len(want[p]))) else None


def build(entry, ports, bufs, switches, dw) -> dict:
    src, dst = reach(switches, entry)
    lines = collections.defaultdict(lambda: collections.defaultdict(list))
    outs = collections.defaultdict(lambda: collections.defaultdict(list))
    for h in sorted(entry):
        u, v = h.split("->")
        mu, mv = _N.match(u), _N.match(v)
        if mu[1] == "M4K_BUFFER":
            if v in dst or (mv[1] == "LOCAL_INTERCONNECT" and not mv[2].startswith(BLOCK_COLS)):
                outs[mu[2]][int(mu[3])].append(v)
        elif mv[1] == "LOCAL_INTERCONNECT" and u in src:
            lines[mv[2]][int(mv[3])].append(u)
    port = collections.defaultdict(dict)
    for c in ports.values():
        if c["verdict"] == "in" and len(c["code"]) == 2:
            for lc in c["logical codes"]:
                ly, k, ln = lc.split(",")
                if ly == LAYOUT:
                    port[int(k)][int(ln)] = c["code"]
    buf = {int(k.split(",")[1]): int(k.split(",")[2]) for k in bufs if k.split(",")[0] == LAYOUT}
    if sorted(port) != list(range(NA)) or sorted(buf) != list(range(ND)) or any(b != k for k, b in buf.items()):
        raise SystemExit(f"m9ksites: ports {sorted(port)}, buffers {buf}: not one port code for every address bit and buffer k for data bit k")
    fw, bw = collections.defaultdict(list), collections.defaultdict(list)
    for h in switches:
        if "->" in h and h not in entry:
            fw[h.split("->")[0]].append(h.split("->")[1])
            bw[h.split("->")[1]].append(h.split("->")[0])
    sites, les = {}, line_les(dw)
    for s in sorted(set(lines) | set(outs), key=lambda s: tuple(map(int, re.findall(r"\d+", s)))):
        p = {k: {ln: c for ln, c in sorted(port[k].items()) if ln in lines[s]} for k in range(NA)}
        q = {b: [buf[b], outs[s].get(buf[b], [])] for b in range(ND)}
        used = sorted({ln for c in p.values() for ln in c})
        missing = [f"q{b}" for b in q if not q[b][1]] + ([] if match(p) else ["address"]) + (["clock"] if s in OTHER_CLOCK else [])
        near = {b: labs_reached(fw, q[b][1], les=les) for b in q if q[b][1]}
        from_ = {k: les_reaching(bw, [u for ln in c for u in lines[s][ln]]) for k, c in p.items()}
        drive = les_reaching(bw, [u for k, c in p.items() if k not in from_ or not from_[k] for ln in c for u in lines[s][ln]], 999, 99999)
        sites[s] = {"drive": drive or [], "near": {b: n for b, n in near.items() if n}, "from": {k: n for k, n in from_.items() if n}, "ready": not missing, "missing": missing, "lines": {ln: lines[s][ln] for ln in used}, "ports": p, "outputs": q}
    return sites


def main() -> int:
    entry = {h for h in load(os.path.join(OUT, "entry106_codes.json")) if not h.startswith("_")}
    sites = build(entry, load(sys.argv[1])["codes"], load(sys.argv[2])["codes"],
                  load(sys.argv[3] if len(sys.argv) > 3 else os.path.join(OUT, "strict_switches_goald.json")), load(os.path.join(OUT, "limux_dw.json")))
    json.dump({"_about": "#106: mapping/m9ksites.py", "layout": LAYOUT, "sites": sites}, open(os.path.join(OUT, "m9k_strict.json"), "w"), indent=0)
    ok = [s for s in sites if sites[s]["ready"]]
    print(f"{len(ok)} of {len(sites)} sites ready: {' '.join(ok)}")
    print("missing:", dict(collections.Counter(m for s in sites.values() for m in s["missing"]).most_common()))
    return 0


if __name__ == "__main__":
    sys.exit(main())


def we_line_ok(site: str, ln) -> bool:
    """May a RAM's write enable use this line?  Not line 18 at X13 (#106, 1 January 2027).  Quartus refuses a route of ours from a register to the write
    enable whose interconnect is below about 0.25 ns at the fast corner (message 170086, "internal hold"): dropped at up to 0.228, kept from 0.248; all nine
    dropped ones took this line.  Its own timing analysis shows a positive hold slack there (about 0.23 ns), so this avoids a fitter's margin, not a
    known failure.  The next fastest measured route, at X25, is at 0.284 ns.  The name alone doesn't decide (the same wires are kept under more load), so the line
    is left out whatever drives it.  results/hold on the results branch."""
    return not (site.startswith("X13_") and int(ln) == 18)
