# SPDX-License-Identifier: GPL-3.0-or-later
"""#47: an LE that hands out its LUT's output while its register is in use needs a select of its own for that output.  Which ways out of the LE are
validated: those seen in designs identical to Quartus's build.  Read from the design as built (the netlist step adds LUTs in front of a RAM after
packing: a look at the packed design alone misses them, 1 Jan 2027, PicoRV32)."""
import json
import re

# {ways out of the LE: cells in designs identical to Quartus's build, 1 Jan 2027: 60 designs with RAMs (#96, #106)}
SEEN = {("even buffer",): 45, ("odd buffer",): 39, ("local line",): 24}      # both at once: in trial builds only (PicoRV32, #96), not accepted


def cells(side: str, routed: str) -> dict:
    """{registered LE whose LUT output is read: its ways out}"""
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
        if re.search(r"/LE1[35]_", c["attributes"]["NEXTPNR_BEL"]):
            ways.add("LE13 or LE15")                     # seen by any way out at LE 0 to 12 and 14 in 2,690 identical designs, never at these (2 Jan 2027, #47)
        out[i] = tuple(sorted(ways))
    return out


def refused(found: dict) -> dict:
    """those with a way out that no identical design shows"""
    return {i: w for i, w in found.items() if w not in SEEN}
