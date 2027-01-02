# SPDX-License-Identifier: GPL-3.0-or-later
"""#47: an LE that hands out its LUT's output while its register is in use needs a select of its own for that output.  Which ways out of the LE are
validated: those seen in designs identical to Quartus's build.  Read from the design as built (the netlist step adds LUTs in front of a RAM after
packing: a look at the packed design alone misses them, 1 Jan 2027, PicoRV32)."""
import json
import os
import re

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# LE 13 and 15 (carry chains only) show neither one way out nor two in an identical design: refused there (Kepler, #96)
# In every cell of an identical design the register takes the same LUT's output: a register fed from elsewhere beside a LUT that is read is refused
ELSEWHERE = "register fed from elsewhere"


def seen() -> dict:
    """{(ways out, the LE's number in its LAB): cells in designs identical to Quartus's build}: one way from out/twoout_one_seen.json, two from
    out/twoout_seen.json.  Nothing else is accepted (Kepler, #96)."""
    n = {}
    for f, ways_out in (("twoout_one_seen.json", 1), ("twoout_seen.json", 2)):
        for d in json.load(open(os.path.join(HERE, "out", f)))["designs"]:
            for ways, les in d["ways out at LE"].items():
                for le, k in les.items():
                    key = tuple(ways.split(" + ")), int(le)
                    if len(key[0]) == ways_out:
                        n[key] = n.get(key, 0) + k
    return n


def cells(side: str, routed: str) -> dict:
    """{registered LE whose LUT output is read: (its ways out, its number in the LAB)}"""
    s = json.load(open(side))
    design = s["design"]
    m = next(iter(json.load(open(routed))["modules"].values()))
    by_bit = {b: n for n in m["netnames"].values() for b in n["bits"]}
    readers = {}                                         # {net bit: cells that read it}
    for n, c in m["cells"].items():
        for q, bs in c["connections"].items():
            if c["port_directions"][q] == "input":
                for b in bs:
                    readers.setdefault(b, set()).add(n)
    out = {}
    for i, d in design.items():
        if not d.get("registered"):
            continue
        c = m["cells"].get(i)
        if c is None:
            raise SystemExit(f"{i}: not in the routed design")
        bit = c["connections"]["F"][0]
        if not readers.get(bit, set()) - {f"r_{i}"}:
            continue                                     # only its own register reads the LUT
        r = by_bit[bit]["attributes"].get("ROUTING", "")
        ways = {"local line"} if re.search(r"/LL\d+", r) else set()
        ways |= {("odd" if int(b) % 2 else "even") + " buffer" for b in re.findall(r"/BUF(\d+)", r)}
        if m["cells"][f"r_{i}"]["connections"]["D"][0] != bit:
            ways.add(ELSEWHERE)
        out[i] = tuple(sorted(ways)), int(re.search(r"/LE(\d+)_", c["attributes"]["NEXTPNR_BEL"])[1])
    return out


def refused(found: dict) -> dict:
    """those with a way out that no identical design shows at that LE number"""
    ok = seen()
    return {i: (w, le) for i, (w, le) in found.items() if (w, le) not in ok}
