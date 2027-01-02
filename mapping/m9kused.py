#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#106 (Kepler's review, criterion 6): how many of the M9K entry's switches and of the address pins' port codes at the usable sites
have been used in a certified design identical to Quartus's build.  The rest stands on the gate (rules, sweep, dual) alone.

  m9kused.py RECORDS.json [...] [--out FILE] [--table] [--ram]      (romval.py's records; needs the designs' files in out/)
  --table: write out/entry106_seen.json: the sites with an identical design (the only ones where a ROM is certified, criterion 2), and
  the switches and port codes used in one (the certificate says when a design uses others)
  --ram (with C10LP_RAM106=1, in development): the same for RAMs, from RV_RAM=1 records; --table writes out/entry106ram_seen.json, the only
  positions where a RAM is certified
  --ram --merge SEEN.json [...]: out/entry106ram_seen.json from such files made on several machines (--table there): whatever one of them has

A design counts only if its two files, ours and Quartus's, compare identical again here, and its decoded switches belong to our file."""
import collections
import hashlib
import json
import os
import pickle
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping")]
import m9kblock  # noqa: E402
import m9kdecode  # noqa: E402
import ycheck  # noqa: E402

OUT = os.path.join(HERE, "out")


def merge(files: list) -> int:
    ds = [json.load(open(f)) for f in files]
    ports = {}
    for d in ds:
        for s, p in d["ports"].items():
            for k, lines in p.items():
                ports.setdefault(s, {}).setdefault(k, set()).update(lines)
    out = {"_about": " + ".join(d["_about"] for d in ds), **{k: sorted({x for d in ds for x in d.get(k, [])}) for k in ("sites", "sites of 16-256 words", "sites of 10-36 bits", "seen")},
           "ports": {s: {k: sorted(v) for k, v in sorted(p.items())} for s, p in sorted(ports.items())}}
    json.dump(out, open(os.path.join(OUT, "entry106ram_seen.json"), "w"), indent=0)
    print(f"{len(ds)} files: {len(out['sites'])} + {len(out['sites of 16-256 words'])} positions, {len(out['seen'])} switches, "
          f"{sum(len(v) for p in ports.values() for v in p.values())} port codes")
    return 0


def ram(a: list, tops: set) -> int:
    """The RAM part: only files of certified designs that compare identical again here, and only blocks that decode as a RAM without a problem."""
    if not m9kdecode.ram_on():
        raise SystemExit("m9kused: --ram needs C10LP_RAM106=1")
    entry = {h for h in json.load(open(os.path.join(OUT, "entry106ram_codes.json"))) if not h.startswith("_")}
    ready = {s for s, x in json.load(open(os.path.join(OUT, "m9kram_strict.json")))["sites"].items() if x["ready"]}
    sites, sw, pc, left = {k: collections.Counter() for k in (False, True, "wide")}, collections.Counter(), collections.Counter(), []
    for t in sorted(tops):
        try:
            mine, q = (open(os.path.join(OUT, n), "rb").read() for n in (f"ypnr_{t}.rbf", f"quartus_{t}_forced.rbf"))
            d = pickle.load(open(os.path.join(OUT, f"decoded_{t}.pkl"), "rb"))
        except FileNotFoundError as e:
            left.append(f"{t}: no {os.path.basename(e.filename)}")
            continue
        # a ROM beside the RAMs (told apart as the decoder does, by its mode) has an evidence table of its own
        here = {s for s in ready if (r := m9kblock.read(mine, s, ram=True))["used"] and r["mode"] != "rom"}
        small = {s: m9kblock.read(mine, s, ram=True)["layout"] == m9kblock.X36 for s in here}
        pins = {s: m9kdecode.ram_ports(mine, s, small=small[s]) for s in here}
        if ycheck.whole_file(mine, q) or d["sha256"] != hashlib.sha256(mine).hexdigest() or not here or any(p[2] for p in pins.values()):
            left.append(f"{t}: the files in out/ aren't those of the record, or hold no RAM that decodes")
            continue
        for s in here:                                   # #96: 10 to 36 bits apart, with evidence of their own
            wide = any(ln is not None for k, ln in pins[s][0].items() if k[0] == "D" and int(k[1:]) > 8)
            sites["wide" if wide else small[s]][s] += 1
        sw.update(x for h in d["result"]["switches"] if all(isinstance(n, str) for n in h) and (x := "->".join(h)) in entry)
        pc.update((s, k, ln) for s, p in pins.items() for k, ln in p[0].items() if ln is not None)
    print(f"{len(tops) - len(left)} identical RAM designs, {len(left)} left out {left[:3]}; positions: 512 words {dict(sites[False])}, 16-256 words {dict(sites[True])}, 10-36 bits {dict(sites['wide'])}; "
          f"{len(sw)} of {len(entry)} RAM entry switches used, {len(pc)} port codes")
    if "--table" in a:
        if left or not any(sites.values()):
            raise SystemExit("m9kused: no table: designs left out, or none")
        ports = {}
        for s, k, ln in sorted(pc):
            ports.setdefault(s, {}).setdefault(k, []).append(ln)
        json.dump({"_about": f"#106: what {len(tops)} certified RAM designs identical to Quartus's build have used (mapping/m9kused.py --ram)",
                   "sites": sorted(sites[False]), "sites of 16-256 words": sorted(sites[True]), "sites of 10-36 bits": sorted(sites["wide"]), "ports": ports, "seen": sorted(sw)}, open(os.path.join(OUT, "entry106ram_seen.json"), "w"), indent=0)
    return 0


def main() -> int:
    a = sys.argv[1:]
    if "--merge" in a:
        return merge([f for f in a if f.endswith(".json")])
    dest = a[a.index("--out") + 1] if "--out" in a else None
    tops = {k for f in a if f.endswith(".json") and f != dest for k, r in json.load(open(f)).items() if r["certified"] and r["identical"]}
    if "--ram" in a:
        return ram(a, tops)
    ready = {s for s, x in json.load(open(os.path.join(OUT, "m9k_strict.json")))["sites"].items() if x["ready"]}
    codes = {(s, k, ln): c for s, p in m9kdecode.port_codes().items() if s in ready for k, lines in p.items() for ln, c in lines.items()}
    entry, near = m9kdecode.entry_switches(), {}
    for h in entry:                                      # the site a switch belongs to: the M9K node's
        near[h] = next((f"X{x}_Y{y}" for n in h for x, y in [n.split("_X")[1].split("_N")[0].split("_Y")] if x in ("13", "25")), None)
    seen_sites = set()
    sw, pc, left = collections.Counter(), collections.Counter(), []
    for t in sorted(tops):
        try:
            mine, q = (open(os.path.join(OUT, n), "rb").read() for n in (f"ypnr_{t}.rbf", f"quartus_{t}_forced.rbf"))
            d = pickle.load(open(os.path.join(OUT, f"decoded_{t}.pkl"), "rb"))
        except FileNotFoundError as e:
            left.append(f"{t}: no {os.path.basename(e.filename)}")
            continue
        if ycheck.whole_file(mine, q) or d["sha256"] != hashlib.sha256(mine).hexdigest():
            left.append(f"{t}: the files in out/ aren't those of the record")
            continue
        sw.update(h for h in d["result"]["switches"] if h in entry)
        for s in ready:
            if m9kblock.read(mine, s)["used"]:
                seen_sites.add(s)
                pc.update(x for x, c in codes.items() if x[0] == s and all(m9kblock.is_set(mine, y) for y in c))
    usable = {h for h in entry if near[h] in ready}
    res = {"designs": len(tops) - len(left), "left out": left,
           "entry switches": len(entry), "of them at usable sites": len(usable), "entry switches used": len(sw),
           "used at usable sites": len(set(sw) & usable), "uses of the used ones, total": sum(sw.values()),
           "port codes at usable sites": len(codes), "port codes used": len(pc), "sites": len(ready),
           "port codes used per site": {s: sum(x[0] == s for x in pc) for s in sorted(ready)}}
    print("\n".join(f"{k}: {v if not isinstance(v, list) else len(v)}" for k, v in res.items() if k != "port codes used per site"))
    n = sorted(res["port codes used per site"].values())
    print(f"port codes used per site: {n[0]} to {n[-1]}, median {n[len(n) // 2]}")
    if "--table" in a:
        ports = {}
        for s, k, ln in sorted(pc):
            ports.setdefault(s, {}).setdefault(str(k), []).append(ln)
        json.dump({"_about": f"#106: what {res['designs']} certified ROM designs identical to Quartus's build have used (mapping/m9kused.py): sites, "
                             "switches into and out of the block, address port codes (site: pin: lines)",
                   "sites": sorted(seen_sites), "ports": ports, "seen": sorted(map("->".join, sw))}, open(os.path.join(OUT, "entry106_seen.json"), "w"), indent=0)
        print(f"out/entry106_seen.json: {len(seen_sites)} sites")
    if dest:
        json.dump(res, open(dest, "w"), indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
