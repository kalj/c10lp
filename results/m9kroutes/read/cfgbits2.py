import pickle, collections, re
o = pickle.load(open("all.pkl", "rb"))
def val(r, b): return 0 if any(p.startswith(f"config bit {b} is") for p in r["config problems"]) else 1
for b in ("(-10, -32)", "(-5, -17)", "(-11, -32)"):
    t = collections.Counter()
    for r in o:
        x, y = r["site"][1:].split("_Y")
        ci = sorted({int(h.rsplit("_I", 1)[1]) for h in r["hops"] if re.search(rf"->M4K_LEFT_CONTROL_INPUT_X{x}_Y{y}_N0_I\d+$", h)})
        clk = sorted({h.split("->")[1].split("_X")[0] + "_I" + h.rsplit("_I", 1)[1] for h in r["hops"] if re.search(rf"->(BLK_CLK\w*|M4K_\w*CLK\w*)_X{x}_Y{y}_", h)})
        t[(tuple(ci), tuple(clk), val(r, b))] += 1
    print(b)
    for k, v in sorted(t.items(), key=lambda z: -z[1])[:14]: print("  ", v, "control inputs", k[0], "clock", k[1], "as table" if k[2] else "OTHER")
