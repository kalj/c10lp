# from wrapper debug logs: every arc with "no route found": net, source wire (LE position), sink wire
import re, sys, glob, collections, json
rows = []
for f in sorted(glob.glob(sys.argv[1] + "/*.log")):
    t = open(f).read()
    top = re.search(r"TOP=(\S*)", t)[1]; reg = re.search(r"C10LP_REGION=(\S*)", t)[1]; seed = re.search(r"--seed (\d+)", t)
    for m in re.finditer(r"Routing arc \d+ on net (\S+) \(\d+ arcs total\):\n  source \.\.\. (\S+)\n  sink \.\.\.\.\. (\S+)\n(?:.*\n){0,3}?  no route found", t):
        rows.append({"top": top, "region": reg, "seed": seed and seed[1], "net": m[1], "source": m[2], "sink": m[3], "log": f.rsplit("/", 1)[1]})
pos = collections.Counter(re.search(r"/(LE\d+)_", r["source"])[1] if re.search(r"/(LE\d+)_", r["source"]) else r["source"] for r in rows)
print(len(rows), "unroutable arcs; source position:", dict(pos.most_common()))
for r in rows: print(r["top"], r["region"], "seed", r["seed"], r["net"], r["source"], "->", r["sink"])
json.dump(rows, open(sys.argv[2], "w"), indent=0)
