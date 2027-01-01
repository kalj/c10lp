"""hold-run/welines.py: every registered WE branch with STA (sta_we/<design>/we.out): fast-corner ic of register -> porta_we_reg, the route,
shape, site, line (LI index at the block), control input, and whether the route is alone on its wires (no other path of the net shares
a wire after the LE_BUFFER; paths rebuilt with branch points from the design's back-annotated fuzz.rcf). -> we_measured.json"""
import json, re, os, collections
N = re.compile(r"([A-Z0-9_]+):X(\d+)Y(\d+)S\d+I(\d+)")
def paths(rcf, sig):
    i0 = rcf.find(f"signal_name = {sig} {{\n")
    if i0 < 0: return []
    blk = rcf[i0:rcf.index("\n}", i0)]; out = []; cur = []; labels = {}
    for l in blk.split("\n")[1:]:
        l = l.strip()
        if not l: cur = []; continue
        m = re.match(r"branch_point = (\S+);", l)
        if m: cur = list(labels[m[1]]); continue
        m = re.match(r"label = (\S+), (\w+:X\d+Y\d+S0I\d+);", l)
        if m: cur.append(m[2]); labels[m[1]] = list(cur); continue
        m = re.match(r"(\w+:X\d+Y\d+S0I\d+);", l)
        if m: cur.append(m[1]); continue
        if l.startswith("dest"): out.append((list(cur), l))
    return out
rows = []
for f, src in (("we_reg_oner4.json", "register"), ("we_reg_other.json", "register")):
    for b in json.load(open(f)):
        w = f"sta_we/{b['design']}"
        if not os.path.exists(w + "/we.out"): continue
        ic = None
        for l in open(w + "/we.out"):
            if l.startswith("W\t"):
                _, c, s, fr, to, th = (l.rstrip("\n").split("\t") + [""])[:6]
                if fr == b["signal"] and c.startswith("Fast"):
                    x = [float(t.split("/")[-1]) for t in th.split() if "/ic/" in t]
                    if x and (ic is None or x[0] < ic): ic = x[0]
        if ic is None: continue
        ps = paths(open(w + "/fuzz.rcf").read(), b["signal"])
        we = [p for p, d in ps if "PORTAWE" in d and p[-len(b["route"]):] == b["route"]]
        others = [p for p, d in ps if not ("PORTAWE" in d and p[-len(b["route"]):] == b["route"])]
        shared = sorted({x for p in others for x in p} & set(b["route"][1:]))
        li = [N.match(x) for x in b["route"] if x.startswith("LOCAL_INTERCONNECT")][-1]; ct = N.match(b["route"][-1])
        rows.append(dict(design=b["design"], signal=b["signal"], route=b["route"], shape=" -> ".join(N.match(x)[1] for x in b["route"]),
            site=f"X{ct[2]}_Y{ct[3]}", line=int(li[4]), ctl="I" + ct[4], ic=ic, alone=not shared, shared=shared, fanout=len(ps), dropped=b["dropped"]))
json.dump(rows, open("we_measured.json", "w"), indent=0)
print(len(rows), "registered WE branches with a fast-corner ic")
