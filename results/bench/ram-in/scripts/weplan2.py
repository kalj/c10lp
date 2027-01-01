# WE-only top-up plan (Tycho: >=10 uses per half at each row): for each WE line seen at all three rows of a column,
# force WE through it (chain [line, CONTROL_INPUT I11]) until each row and half has TARGET planned+existing uses.
# half by seed parity (even = measurement A, odd = test B), as in the ramp and ramforce2 runs.
import json, re, sys, collections
R = "/home/kalle/claude-c10lp-workdir/ram106-run"
col, seed0, outp = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]; TARGET = int(sys.argv[4]) if len(sys.argv) > 4 else 13
c = json.load(open(f"{R}/wecount.json")); cls = collections.defaultdict(dict)
for k, v in c.items():
    m = re.match(r"LOCAL_INTERCONNECT_X(\d+)_Y(\d+)_N0_I(\d+)->M4K_LEFT_CONTROL_INPUT_X(\d+)_Y\d+", k)
    if m and int(m[1]) == col and m[4] == m[1]: cls[int(m[3])][int(m[2])] = v
WEG = {16,18,20,22,25,26,29,31,33,35,54,58,62,66,74,76,79,83}   # Tycho 1 Jan: WE-group lines only
need = []   # (row, half, line) once per missing use
for l in sorted(WEG):
    d = cls.get(l, {})
    if l not in WEG: continue
    for y, v in ((y_, d.get(y_, [0, 0])) for y_ in (9, 10, 11)):
        for h in (0, 1): need += [(y, h, l)] * max(0, TARGET - v[h])
seeds = {0: seed0 if seed0 % 2 == 0 else seed0 + 1, 1: seed0 + 1 if seed0 % 2 == 0 else seed0}
builds = []
for y, h, l in sorted(need, key=lambda t: (t[1], t[0], t[2])):
    s = seeds[h]; seeds[h] += 2
    L = f"LOCAL_INTERCONNECT_X{col}_Y{y}_N0_I{l}"
    builds.append({"site": f"X{col}_Y{y}", "seed": s, "probes": [{"pin": "WE", "switch": f"{L}->M4K_LEFT_CONTROL_INPUT_X{col}_Y{y}_N0_I11",
                   "chain": [L, f"M4K_LEFT_CONTROL_INPUT_X{col}_Y{y}_N0_I11"]}]})
json.dump({"builds": builds}, open(outp, "w"), indent=0)
print(f"X{col}: {len(cls)} lines, {sum(len(d) == 3 for d in cls.values())} at 3 rows; {len(builds)} builds, seeds {seed0}..{max(seeds.values())}")
