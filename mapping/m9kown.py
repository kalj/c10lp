"""mapping/m9kown.py: F2 (#106): ownership subtraction for measured M9K block-route codes (Kepler on #106, comment
8231584119: oversized codes carry cells a certified PIP into a DIFFERENT destination owns, i.e. a hop that travels
with the measured one).  From each code (mapping/m9kcodes.py / m9kcodes_in.py output) remove every cell that the
routing table gives to a certified PIP whose destination differs from the hop's.  Cells owned only by uncertified PIPs,
or by PIPs into the same destination, stay.
  python3 mapping/m9kown.py TABLE.jsonl.gz CODES.json OUT.json
TABLE: checks/own77/export_bits.py output (one line per PIP: {"pip", "bits": [[frame, byte, bit], ...], "status"}).
OUT: the codes in the same form, each hop with "removed": [[cell, owner PIP], ...] where any; prints the code-size
table before and after (hops with >= 10 uses) and the codes left empty."""
import json, gzip, sys, collections
own = collections.defaultdict(list)                    # cell -> [(pip, destination)] of certified PIPs
for line in gzip.open(sys.argv[1], "rt"):
    r = json.loads(line)
    if r["bits"] and not r["status"].startswith("not"):
        for b in r["bits"]:
            own[tuple(b)].append((r["pip"], r["pip"].split("->")[1]))
src = json.load(open(sys.argv[2])); flat = "hops" not in src; hops = src if flat else src["hops"]
out, sizes = {}, collections.Counter()
for h, v in hops.items():
    d = h.split("->")[1]; keep, rem = [], []
    for c in v["cells"]:
        o = [p for p, dd in own.get(tuple(c[:3]), ()) if dd != d]
        (rem if o else keep).append(c if not o else [c, sorted(o)[0]])
    out[h] = {**v, "cells": keep, **({"removed": rem} if rem else {})}
    if v["uses"] >= 10:
        sb = min(len(v["cells"]), 5); sa = min(len(keep), 5); sizes[(sb, sa)] += 1
res = out if flat else {**src, "hops": out}
json.dump(res, open(sys.argv[3], "w"))
bef = collections.Counter(); aft = collections.Counter()
for (b, a), n in sizes.items(): bef[b] += n; aft[a] += n
lab = lambda k: "5+" if k == 5 else str(k)
print("uses >= 10, code size before:", {lab(k): bef[k] for k in sorted(bef)}, "after:", {lab(k): aft[k] for k in sorted(aft)})
print("oversized (3+) -> 2 cells:", sum(n for (b, a), n in sizes.items() if b >= 3 and a == 2),
      "| oversized still 3+:", sum(n for (b, a), n in sizes.items() if b >= 3 and a >= 3),
      "| 1-cell changed:", sum(n for (b, a), n in sizes.items() if b == 1 and a != 1),
      "| 2-cell changed:", sum(n for (b, a), n in sizes.items() if b == 2 and a != 2),
      "| non-empty -> empty:", sum(n for (b, a), n in sizes.items() if b > 0 and a == 0),
      "| hops with a cell removed (all uses):", sum(1 for v in out.values() if v.get("removed")))
