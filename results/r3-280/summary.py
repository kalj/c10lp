#!/usr/bin/env python3
"""r3-280 summary: per-chunk certified / seeded / findings / undecided, totals, by-kind counts, and the comparison with
r3-276's CTL=all chunks (results/r3-276/ctlall/ccall_chunkNN.json.gz copies in ../r3-276ctl-run)."""
import collections, glob, gzip, json, os, sys
D = os.path.dirname(os.path.abspath(__file__)); OLD = os.path.join(os.path.dirname(D), "r3-276ctl-run")
hdr = open(os.path.join(D, "summary.hdr")).read() if os.path.exists(os.path.join(D, "summary.hdr")) else ""
def kind(h):
    u, v = h.split("->"); return u.split("_X")[0] + "->" + v.split("_X")[0]
def hops(lst): return {f["hop"] for f in lst}
print(hdr.rstrip())
tot, F, U, oldF = collections.Counter(), [], [], set()
caught = missed = 0
for p in sorted(glob.glob(os.path.join(D, "cc280_chunk*.json.gz"))):
    c = os.path.basename(p)[6:13]; j = json.load(gzip.open(p, "rt")); s = j["seeded"]
    a = sum(v for k, v in s.items() if k.endswith("|caught")); m = sum(v for k, v in s.items() if k.endswith("|missed"))
    caught += a; missed += m; tot.update(j["certified"]); F += j["findings"]; U += j.get("undecided", [])
    o = os.path.join(OLD, f"ccall_{c}.json.gz"); of = hops(json.load(gzip.open(o, "rt"))["findings"]) if os.path.exists(o) else set()
    oldF |= of; nf, nu = hops(j["findings"]), hops(j.get("undecided", []))
    print(f"## {c}: certified {j['certified']}; seeded caught {a} / missed {m}; findings {len(nf)}, undecided {len(nu)}"
          f" | CTL=all flags {len(of)}: still flagged {len(of & nf)}, now undecided {len(of & nu)}, cleared {len(of - nf - nu)}; new flags {len(nf - of)}")
nf, nu = hops(F), hops(U)
print(f"\n## TOTALS: certified codes {dict(tot)}\n## seeded drops: caught {caught}, missed {missed}")
print(f"## findings {len(F)} by kind {collections.Counter(kind(f['hop']) for f in F).most_common()}")
print(f"## undecided {len(U)} by kind {collections.Counter(kind(f['hop']) for f in U).most_common()}")
print(f"## vs r3-276 CTL=all ({len(oldF)} flags): still flagged {len(oldF & nf)}, now undecided {len(oldF & nu)}, cleared {len(oldF - nf - nu)}; new flags {len(nf - oldF)}")
