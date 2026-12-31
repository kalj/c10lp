# Tycho 31 Dec: b2 / b6 / b7 (UART, original source, 0610aab): router2 routes everything (overuse 0) but misses the 100 MHz
# target. For each critical-path net of each router2 run (debug wrapper logs): the wires nextpnr used, the Manhattan LAB
# distance, and the shortest path in the certified switch set (out/strict_switches_goald.json) from the source's LE
# buffer to any local line of the sink's LAB
import json, re, sys, glob, collections
d = json.load(open("out/strict_switches_goald.json")); g = collections.defaultdict(list)
for h in d:
    u, v = h.split("->"); g[u].append(v)
def lab(w):
    m = re.search(r"_X(\d+)_Y(\d+)_", w); return (int(m[1]), int(m[2]))
def bfs(src, dlab):
    seen = {src: 0}; q = collections.deque([src])
    while q:
        w = q.popleft()
        if w.startswith("LOCAL_INTERCONNECT") and lab(w) == dlab: return seen[w]
        for v in g.get(w, ()):
            if v not in seen: seen[v] = seen[w] + 1; q.append(v)
    return None
rows = []
for f in sorted(glob.glob(sys.argv[1] + "/*.log")):
    t = open(f).read()
    if "--router router2" not in t or "Max frequency" not in t: continue
    top = re.search(r"TOP=(\S+)", t)[1]; seed = re.search(r"--seed (\d+)", t)[1]
    mhz = float(re.findall(r"Max frequency for clock '\w+': ([\d.]+) MHz \(FAIL", t)[-1])
    crit = t[t.index("Critical path report for clock"):]
    crit = crit[:crit.index("Info: Max frequency") if "Info: Max frequency" in crit else len(crit)]
    for m in re.finditer(r"routing\s+([\d.]+)\s+[\d.]+ Net (\S+) \((\d+),(\d+)\) -> \((\d+),(\d+)\)\n((?:Info:\s{10,}.*\n)+)", crit):
        wires = [l for l in m[7].splitlines() if re.search(r"\d\.\d+ X\d+Y\d+/", l)]
        src = re.search(r"X(\d+)Y(\d+)/BUF(\d+)/", wires[-1]) if wires else None
        sx, sy, dx, dy = map(int, m.group(3, 4, 5, 6))
        sp = bfs(f"LE_BUFFER_X{src[1]}_Y{src[2]}_N0_I{src[3]}", (dx, dy)) if src else None
        rows.append({"box": top[-2:].lstrip("_"), "seed": seed, "MHz": mhz, "net": m[2], "ns": float(m[1]), "from": (sx, sy), "to": (dx, dy),
                     "LAB distance": abs(sx - dx) + abs(sy - dy), "wires used": len(wires), "certified shortest": sp})
json.dump(rows, open(sys.argv[2], "w"), indent=0)
for r in sorted(rows, key=lambda r: (r["box"], r["seed"], -r["ns"])):
    if r["ns"] >= 2: print(r["box"], "seed", r["seed"], f'{r["MHz"]:.0f} MHz', r["net"], r["from"], "->", r["to"], "dist", r["LAB distance"], "wires", r["wires used"], "shortest certified", r["certified shortest"], f'{r["ns"]:.2f} ns')
