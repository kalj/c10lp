# mkdesign.py I [SEED]: the pilot design for the I-th PIP of the draw's order (COUNTING.md): prints "TOP V REGIONS OUTREGION".
import sys, json, re
sys.path[:0] = ["/home/kalle/claude-c10lp-workdir/c10lp-t293/" + d for d in ("lib", "flow", "mapping")]
import basegen as B
i = int(sys.argv[1]); D = json.load(open("/home/kalle/claude-c10lp-workdir/t293-run/draw.json")); p = D["order"][i]
labs = {(x, y) for (x, y), f0, l0 in B.labs()}; xs = sorted({x for x, y in labs}); ys = sorted({y for x, y in labs})
def box(w):
    m = re.search(r"_X(\d+)_Y(\d+)_", w); x, y = int(m[1]), int(m[2])
    y = min(max(y, ys[0]), ys[-1])
    while (x, y) not in labs and x <= xs[-1]: x += 1
    if (x, y) not in labs:
        x = max(xx for xx in xs if (xx, y) in labs)
    return f"{x},{y},{x},{y}"
u, v = p.split("->"); top = "t84_%03d" % i
src = open("/home/kalle/claude-c10lp-workdir/c10lp-t293/examples/cnt4.v").read().replace("module top(", f"module {top}(")
vf = f"/home/kalle/claude-c10lp-workdir/t293-run/designs/{top}.v"; open(vf, "w").write(src)
print(top, vf, box(u), box(v), p)
