#!/usr/bin/env python3
"""#77 whole-corpus A1 screen (local only; only findings leave benny).  chunk.py I N: builds of chunk I of N (corpus
shuffled with seed 77), routing-zone bits as mkbuilds.py ("filtered": true), own_design v3 on the seeded table;
keeps certified A1 candidates, A1d entries and certified-PIP use counts in chunk_I.json, then deletes the builds file."""
import gzip, json, os, random, subprocess, sys, collections
H = os.path.dirname(os.path.abspath(__file__)); O = os.path.dirname(H)
sys.path.insert(0, O)
os.environ.setdefault("C10LP", os.path.join(O, "..", "c10lp-own77"))
import mkbuilds
i, n = int(sys.argv[1]), int(sys.argv[2])
names = sorted(e.name[:-11] for e in os.scandir(mkbuilds.CORPUS) if e.name.endswith(".route.json"))
random.Random(77).shuffle(names)
mine = names[i::n]
lst = os.path.join(H, f"tmp_{i}.list"); bf = os.path.join(H, f"tmp_{i}.jsonl.gz"); bf2 = os.path.join(H, f"tmp_{i}f.jsonl.gz")
open(lst, "w").write("\n".join(m for m in mine if os.path.exists(os.path.join(mkbuilds.CORPUS, m + ".rbf"))) + "\n")
import contextlib, io
with contextlib.redirect_stdout(io.StringIO()):
    mkbuilds.bits(lst, bf)
cert = {}
for l in gzip.open(os.path.join(H, "table_seeded15.jsonl.gz"), "rt"):
    e = json.loads(l); cert[e["pip"]] = bool(e["bits"]) and not e["status"].startswith("not")
use = collections.Counter(); nb = 0
with gzip.open(bf, "rt") as f, gzip.open(bf2, "wt") as o:
    for l in f:
        e = json.loads(l); e["filtered"] = True; nb += 1
        use.update(p for p in e["pips"] if cert.get(p)); o.write(json.dumps(e) + "\n")
fo = os.path.join(H, f"f_{i}.json")
r = subprocess.run(f"ulimit -v 2000000; exec python3 {O}/v3/own_design.py {H}/table_seeded15.jsonl.gz {bf2} --out {fo}",
                   shell=True, capture_output=True, text=True)
for p in (lst, bf, bf2): os.remove(p)
if r.returncode:
    json.dump({"chunk": i, "error": r.stderr[-2000:]}, open(os.path.join(H, f"chunk_{i}.json"), "w")); sys.exit(1)
d = json.load(open(fo)); os.remove(fo)
out = {"chunk": i, "builds": nb, "counts": d["counts"],
       "A1": [c for c in d["A1 candidates"] if c["certified"]],
       "A1d": [x for x in d["A1d destination candidates"] if any(p["certified"] for p in x["pips into it"])],
       "use": use}
json.dump(out, open(os.path.join(H, f"chunk_{i}.json"), "w"))
print(i, nb, len(out["A1"]), len(out["A1d"]))
