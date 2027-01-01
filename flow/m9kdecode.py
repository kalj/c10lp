# SPDX-License-Identifier: GPL-3.0-or-later
"""#106 (F2): the M9K blocks of a bitstream, for the independent decoder (flow/sdecode.py), with the M9K entry on
(C10LP_ENTRY106 with C10LP_GOALD=1; on by default since 2026-12-31).  From the bits alone, for each of the 56 sites whose block is used:
  configuration, contents  lib/m9kblock.py: every named cell at its value, every other set cell of the block's band explained
  address pins             each pin's port code (out/m9k_strict.json, two cells): exactly one line per pin, or none of its codes'
                           cells set: the pin is unconnected and reads 1 (a ROM of fewer than 512 words; Quartus's builds of such
                           ROMs hold word w at w | those bits, and examples/rom.v read right on the board, 16 of 16).  Only the
                           top pins: a lower constant address bit Quartus connects to a constant, so there is no build to compare with
  clock                    the global clock's cell for the block, and the row clock select of its region (the decoder's rule)
Only a 512x9 ROM is accepted; whatever doesn't fit is a problem, and a problem means no
certificate.

What this rests on (Kepler's review, #106, 31 Dec):
  - The decompiler writes the clock as K.  That is right only because of the check here: the block's clock select, its global clock
    cell, and a decoded row clock.  A decoded row clock has one meaning, the design's global clock: the rule knows that one select
    code and requires its cleared cells; the bits of any other select fit no rule and are unknown to the decoder.
  - Cells of the block that lie outside its band and never vary in Quartus's ROM builds can't be listed here.  The decoder's global
    rule covers them: every bit that differs from the empty design has to be explained.  The same rule covers unused blocks.
  - The proof takes the block as the library cell C10LP_M9K_ROM on both sides (same contents, address, clock).  That the hardware
    block behaves as that cell (one clock of latency, no output register) is shown by Quartus's identical builds, not by the proof.
A missing table (out/m9k_strict.json, out/entry106_codes.json) is an error, never an empty one.  The switches into and out of the block (entry_switches) are decoded like any other switch."""
from __future__ import annotations

import json
import os

import m9kblock
import tablefp

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(HERE, "out")
SITES = [f"X{x}_Y{y}" for x in (13, 25) for y in range(1, 29)]
CLOCK_CELL = (-24, -34)                                # LAB_CLK I5 -> BLK_CLK_BUF I5 (out/m9k_fixed.json clk_global)
REGION = {13: 13, 25: 21}                              # the row clock region of each M9K column


def enabled() -> bool:
    return tablefp.rom_on()


def entry_switches() -> dict:
    """{(source, destination): cells} of the M9K entry."""
    d = json.load(open(os.path.join(OUT, "entry106_codes.json")))
    if ram_on():                                         # a switch in both must have one code
        more = json.load(open(os.path.join(OUT, "entry106ram_codes.json")))
        if bad := [h for h in more if h in d and not h.startswith("_") and sorted(map(tuple, d[h])) != sorted(map(tuple, more[h]))]:
            raise SystemExit(f"entry106ram: another code than entry106 for {bad[:3]}")
        d = {**more, **d}
    return {tuple(h.split("->")): frozenset(tuple(c) for c in cells) for h, cells in d.items() if not h.startswith("_")}


def evidence() -> dict:
    """out/entry106_seen.json: the sites, switches and port codes used in a design identical to Quartus's build (mapping/m9kused.py)."""
    return json.load(open(os.path.join(OUT, "entry106_seen.json")))


def port_codes() -> dict:
    """{site: {address bit: {line: cells}}}"""
    d = json.load(open(os.path.join(OUT, "m9k_strict.json")))["sites"]
    return {s: {int(k): {int(ln): frozenset(m9kblock.cell(s, tuple(o)) for o in code) for ln, code in lines.items()}
                for k, lines in x["ports"].items()} for s, x in d.items()}


def clock_cell(site: str) -> tuple:
    x, y = m9kblock._site(site)
    f, u = CLOCK_CELL
    return (m9kblock.m9kpatch.F[x] + f, *m9kblock._positions(y)[u])


def decode(rbf: bytes, explained, rowclocks, ports: dict | None = None, proven: dict | None = None) -> dict:
    """{"blocks": {site: {"words", "address": {bit: line, None if unconnected}}}, "set": cells, "clear": cells, "problems": [texts]}.
    explained: the cells of the decoded switches; rowclocks: {(region, row)} of the decoded row clock selects."""
    ports = port_codes() if ports is None else ports
    proven = evidence() if proven is None else proven
    out = {"blocks": {}, "set": set(), "clear": set(), "problems": []}
    for site in SITES:
        r = m9kblock.read(rbf, site)
        if not r["used"]:
            continue
        if ram_on() and m9kblock.read(rbf, site, ram=True)["mode"] != "rom":
            decode_ram(rbf, site, explained, rowclocks, out)
            continue
        bad, addr, mine = [], {}, set()
        if site not in proven["sites"]:                  # criterion 2 of #106: by the evidence, not by "routes exist"
            bad.append("no certified ROM identical to Quartus's build at this position yet")
        for k in range(9):
            hit = [ln for ln, c in ports.get(site, {}).get(k, {}).items() if all(m9kblock.is_set(rbf, x) for x in c)]
            if len(hit) == 1:
                addr[k] = hit[0]
                mine |= ports[site][k][hit[0]]
            elif not hit and k in ports.get(site, {}) and not any(m9kblock.is_set(rbf, x) for c in ports[site][k].values() for x in c):
                addr[k] = None                           # unconnected.  A cell of a code not in the table is a bit without a name: a problem
            else:
                bad.append(f"address pin {k}: {'no line' if not hit else f'lines {hit}'} decoded")
        used = [ln for ln in addr.values() if ln is not None]
        if [k for k in addr if addr[k] is None] != list(range(len(used), 9)):
            bad.append(f"unconnected address pins {[k for k in addr if addr[k] is None]}: not the top ones only")
        if len(set(used)) != len(used):
            bad.append("two address pins on one line")
        clk = clock_cell(site)
        r = m9kblock.read(rbf, site, owned=mine | set(explained))
        bad += r["problems"]
        if r["layout"] != (18, 512) or any(w >> 9 for w in r["words"]):
            bad.append(f"layout {r['layout']}: not a 512x9 ROM")
        x, y = m9kblock._site(site)
        if r["clock"] != "BUF" or not m9kblock.is_set(rbf, clk) or (REGION[x], y) not in rowclocks:
            bad.append("the block isn't clocked from the global clock")
        new = [k for k, ln in addr.items() if ln is not None and ln not in proven["ports"].get(site, {}).get(str(k), [])]
        out["blocks"][site] = {"words": r["words"], "address": addr, "new ports": new}
        out["problems"] += [f"M9K {site}: {b}" for b in bad]
        if r["layout"] == (18, 512) and r["clock"]:
            on, off = m9kblock.block_cells(site, (18, 512), r["words"], r["clock"])
            out["set"] |= on | mine | {clk}
            out["clear"] |= off
    return out


def ram_on() -> bool:
    """C10LP_RAM106=1: RAMs in M9K blocks (#106, in development; needs Karl's decision before it is ever a default)"""
    return tablefp.ram_on()


def ram_evidence() -> dict:
    p = os.path.join(OUT, "entry106ram_seen.json")
    return json.load(open(p)) if os.path.exists(p) else {"sites": [], "ports": {}}


def ram_sites(small: bool = False, wide: bool = False) -> set:
    """The positions with a RAM design identical to Quartus's build (out/entry106ram_seen.json; no file: none), for 512 words and for fewer
    (`small`, "sites of 16-256 words") apart: the layouts differ, and one of our first small RAMs' cells was missing (1 Jan).  Without one a RAM is refused: the
    source proof can't find an error that the flow and this decoder share about the block (#106, 1 Jan: the read data's buffers)."""
    return set(ram_evidence().get("sites of 10-36 bits" if wide else "sites of 16-256 words" if small else "sites", []))


def decode_ram(rbf: bytes, site: str, explained, rowclocks, out: dict, table: dict | None = None) -> None:
    """decode() for one block that isn't a ROM: adds it to `out`.  Accepted: a 512x9 RAM, port A writing and port B reading, old data on a read
    of the word being written (the one mode the cell C10LP_M9K_RAM describes), every input connected, the global clock.
    A narrower RAM is one whose data pins above the width show no code; their columns must be 0, and the netlist gets them undefined: if a
    design reads one of those bits, the proof refuses it.
    A RAM of 16 to 256 words is in the 36x256 layout (`small`): address pin 0 and the same top pins of both ports not connected.  Its contents
    are given as 512 words, pin 0 reading 0 and the others 1 (where Quartus puts them); words no address reaches must be 0."""
    small = m9kblock.read(rbf, site, ram=True)["layout"] == m9kblock.X36
    pins, mine, bad = ram_ports(rbf, site, table, small)
    big = small and any(ln is not None for p, ln in pins.items() if p[0] == "D" and int(p[1:]) > 8)            # #96: 10 to 36 bits
    new = site not in (ram_sites(wide=True) if big else ram_sites(small))
    if new and os.environ.get("C10LP_RAM_TRIAL") != "1":  # =1: to collect the first evidence; the file is marked (flow/sdecode.py)
        bad.append("no certified RAM identical to Quartus's build at this position yet")
    r = m9kblock.read(rbf, site, owned=mine | set(explained), ram=True)
    bad += r["problems"]
    if r["mode"] != "dual old":
        bad.append(f"RAM mode {r['mode']}: not supported")
    words = r["words"]
    if big:
        depth = 1 << sum(pins.get(f"A{k}") is not None for k in range(1, 9))
        if any(words[:256 - depth]):
            bad.append(f"contents outside the {depth} words the address pins reach")
    elif small and not any(w >> 9 for w in words):
        words = m9kblock.words512(words)
        depth = 1 << sum(pins.get(f"A{k}") is not None for k in range(1, 9))
        if any(words[:512 - 2 * depth]):
            bad.append(f"contents outside the {depth} words the address pins reach")
    elif r["layout"] != (18, 512) or any(w >> 9 for w in words):
        bad.append(f"layout {r['layout']}: not a RAM of 9 bits")
    clk, (x, y) = clock_cell(site), m9kblock._site(site)
    if r["clock"] != "BUF" or not m9kblock.is_set(rbf, clk) or (REGION[x], y) not in rowclocks:
        bad.append("the block isn't clocked from the global clock")
    wide = next((k for k in range(36 if big else 9) if pins.get(f"D{k}", 0) is None), 36 if big else 9)
    if any(w >> wide for w in words):
        bad.append(f"contents above the {wide} data pins")
    if not big:                                          # the data pins above a 512x9 block's: checked above, not part of it
        pins = {p: ln for p, ln in pins.items() if p[0] != "D" or int(p[1:]) < 9}
    seen = ram_evidence()["ports"].get(site, {})
    out["blocks"][site] = {"kind": "ram", "words": words, "pins": pins, "trial": new, **({"wide": True} if big else {}),
                           "new ports": sorted(p for p, ln in pins.items() if ln is not None and ln not in seen.get(p, []))}
    out["problems"] += [f"M9K {site}: {b}" for b in bad]
    if r["layout"] in ((18, 512), m9kblock.X36) and r["clock"]:
        on, off = m9kblock.block_cells(site, r["layout"], r["words"], r["clock"], r["mode"])
        out["set"] |= on | mine | {clk}
        out["clear"] |= off


def ram_ports(rbf: bytes, site: str, table: dict | None = None, small: bool = False) -> tuple[dict, set, list]:
    """({pin: line}, the cells of their codes, problems) of a 512x9 RAM's inputs (#106, in development): A0-A8 the write address, B0-B8 the
    read address, D0-D8 the data, WE.  Every pin must read exactly one line's code, no line may serve two pins, and no cell of the pins'
    codes may be set beyond the ones read.  The codes: out/m9kram_ports.json (two cells each; lines not in it are never accepted).
    `small`: address pin 0, and the top ones of both ports alike, None (at least 4 address bits: no smaller memory was measured).
    Data pins from the top down (never D0) may be unconnected, None: no line's code, and by the last rule no single cell of one."""
    t = table or json.load(open(os.path.join(OUT, "m9kram_ports.json")))
    at = lambda o: m9kblock.cell(site, tuple(o))  # noqa: E731
    pins, mine, bad, every = {}, {at(o) for o in t["write enable"]}, [], set()
    if not all(m9kblock.is_set(rbf, c) for c in mine):
        bad.append("the write enable's control input isn't selected")
    for pin, lines in t["ports"].items():
        cells = {ln: {at(o) for o in code} for ln, code in lines.items()}
        every |= set().union(*cells.values())
        hit = [ln for ln, c in cells.items() if all(m9kblock.is_set(rbf, x) for x in c)]
        if len(hit) == 1:
            pins[pin] = int(hit[0])
            mine |= cells[hit[0]]
        else:
            bad.append(f"pin {pin}: {'no line' if not hit else f'lines {hit}'} decoded")
    k = max(int(p[1:]) for p in t["ports"] if p[0] == "D")
    while k and f"pin D{k}: no line decoded" in bad:
        bad.remove(f"pin D{k}: no line decoded")
        pins[f"D{k}"] = None
        k -= 1
    if small:
        spare = {f"{p}{j}" for p in "AB" for j in range(9) if f"pin {p}{j}: no line decoded" in bad}
        top = next((j for j in range(8, 4, -1) if f"A{j}" not in spare), 4)
        if spare != {f"{p}{j}" for p in "AB" for j in (0, *range(top + 1, 9))}:
            bad.append(f"a RAM of 256 words or fewer with the address pins {sorted(spare)} not connected")
        else:
            bad = [b for b in bad if b not in {f"pin {p}: no line decoded" for p in spare}]
            pins.update(dict.fromkeys(spare))
    if not small and (high := [p for p, ln in pins.items() if ln is not None and p[0] == "D" and int(p[1:]) > 8]):
        bad.append(f"data pins {high} of a 512x9 block read a line")
    lines = [ln for ln in pins.values() if ln is not None]
    if len(set(lines)) != len(lines):
        bad.append("one line decoded for two pins")
    extra = sorted(c for c in every - mine if m9kblock.is_set(rbf, c))
    if extra:
        bad.append(f"{len(extra)} cells of the pins' codes set beyond the ones read: {extra[:3]}")
    return pins, mine, bad
