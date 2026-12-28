#!/usr/bin/env python3
"""r3-281 summary (no arg) or r3-278v summary ('v278'): per chunk certified / seeded / findings / undecided / verdict
counts, totals and by-kind counts. r3-278v also compares each chunk's certified counts with r3-278's (../r3-278-run)."""
import collections, glob, gzip, json, os, sys
D = os.path.dirname(os.path.abspath(__file__)); V278 = len(sys.argv) > 1 and sys.argv[1] == "v278"
def kind(h):
    u, v = h.split("->"); return u.split("_X")[0] + "->" + v.split("_X")[0]
pat = os.path.join(D, "v278", "cc278v_chunk*.json.gz") if V278 else os.path.join(D, "cc281_chunk*.json.gz")
print(open(os.path.join(D, "summary.hdr")).read().rstrip())
print("# r3-278v: r3-278's 24 chunks unchanged, with --verdicts" if V278 else "# r3-281: edge / hole re-check (edge_hole_all.json.gz, 24,361 targets, 142,155 switches), 51 chunks of <= 478 targets, with --verdicts")
tot, F, U, VC = collections.Counter(), [], [], collections.Counter(); caught = missed = 0
for p in sorted(glob.glob(pat)):
    c = os.path.basename(p).split("_")[1][:7]; j = json.load(gzip.open(p, "rt")); s = j["seeded"]
    a = sum(v for k, v in s.items() if k.endswith("|caught")); m = sum(v for k, v in s.items() if k.endswith("|missed"))
    caught += a; missed += m; tot.update(j["certified"]); F += j["findings"]; U += j.get("undecided", [])
    vf = os.path.join(D, "v278" if V278 else "", f"r3278_verdicts_{c}.json.gz" if V278 else f"r3281_verdicts_{c}.json.gz")
    vd = json.load(gzip.open(vf, "rt")) if os.path.exists(vf) else {}; VC.update(collections.Counter(vd.values()))
    extra = ""
    if V278:
        o = os.path.join(os.path.dirname(D), "r3-278-run", f"cc278_{c}.json.gz")
        oc = json.load(gzip.open(o, "rt"))["certified"] if os.path.exists(o) else None
        extra = f" | r3-278 certified {'identical' if oc == j['certified'] else oc}"
    print(f"## {c}: certified {j['certified']}; seeded caught {a} / missed {m}; findings {len(j['findings'])}, undecided {len(j.get('undecided', []))}; verdicts {len(vd)}{extra}")
print(f"\n## TOTALS: certified codes {dict(tot)}\n## seeded drops: caught {caught}, missed {missed}\n## verdicts by value {dict(VC.most_common())}")
print(f"## findings {len(F)} by kind {collections.Counter(kind(f['hop']) for f in F).most_common()}")
print(f"## undecided {len(U)} by kind {collections.Counter(kind(f['hop']) for f in U).most_common()}")
