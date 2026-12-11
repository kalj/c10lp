import sys, json
sys.path[:0] = ["mapping", "lib", "flow"]
import fzreduce as R, rcfforce as F, xdev, routegraph as G
paths = {tuple(map(int, k.split(","))): v for k, v in json.load(open("/home/kalle/.claude/jobs/87f8aa4f/tmp/c16paths.json")).items()}
seen, pick = set(), []
for lab, p in sorted(paths.items()):
    if p[2] not in seen: seen.add(p[2]); pick.append((lab, p))
cells = {"released (171, 760)": G.cell_of(171, 760), "suspect (168, 755)": G.cell_of(168, 755)}
mk = xdev.FZ_MASKS.index("6969")
for (sx, sy), path in pick:
    e = (sx, sy, 16, sx, sy, 20, mk)
    job = xdev.Job("c10_016", "fz:777:" + "_".join(map(str, e)), (10, 10, 0), "vidor")
    try:
        pr = F.Project(job, R.ROOT)
        brs = F.branches(pr.base_rcf)
        old = brs["D~input"][0][0]
        fits, rbf = pr.force_batch([("D~input", old, path, "DATAD")], want_rbf=True)
    except Exception as ex:
        print(f"LAB {sx},{sy} via {path[2]}: error {str(ex)[:80]}"); continue
    ok = fits and fits[0][0]
    got = {k: (rbf[32 + c[0] * 255 + c[1]] >> c[2]) & 1 if rbf else None for k, c in cells.items()}
    print(f"LAB {sx},{sy} via {path[2]:22s}: honoured {bool(ok)} ({fits[0][1] if fits else ''}); {got}")
