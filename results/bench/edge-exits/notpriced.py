# why the switch model can't price a used LE_BUFFER -> R4 / C4 exit: which branch of switchmodel._bits it reaches, and
# whether the same relative key is priced at other positions
import collections, json, os, sys
os.environ["C10LP_GOALD"] = "1"
C = "/home/kalle/claude-c10lp-workdir/c10lp-115"; os.chdir(C)
sys.path[:0] = [os.path.join(C, d) for d in ("mapping", "lib", "flow", "nextpnr")]
import switchmodel as S
m = S.Model()
d = json.load(open("/home/kalle/claude-c10lp-workdir/edge-run/status.json"))["switches"]
if m.rdrv is None: m.rdrv = S._opt(os.path.join(S.OUT, "r4drv_right.json"), {"legal": {}, "bits": {}})
if m.c4drv is None: m.c4drv = S._opt(os.path.join(S.OUT, "c4drv.json"), {})
res = {}
for h, r in d.items():
    if r["status"] != "not priced": continue
    u, v = h.split("->")
    t = S.typ(u, v)
    if not t: res[h] = "no switch type (typ)"; continue
    key, (ax, ay), _ = t
    ph = (ax + ay) % 4
    if f"{u}->{v}" in (m._fix or {}): res[h] = "hopfix entry (code unknown / refused)"; continue
    if key[2] == "R4" and key[4:6] == (1, 0):
        if key[3] not in m.rdrv["legal"].get(f"{key[1]}|{ph}", []): res[h] = f"R4 right-going: wire not legal for (buffer, phase) in r4drv_right"
        elif not m.rdrv["bits"].get(f"{key[1]}|{key[3]}|{ph}"): res[h] = "R4 right-going: no bits for (buffer, wire, phase)"
        elif S.anchor(ax, ay) is None: res[h] = "R4 right-going: no anchor"
        else: res[h] = "R4 right-going: other"
    elif key[2] == "R4" and key[4:6] == (-3, 0):
        res[h] = "R4 left-going (r4drv rule) returns nothing"
    elif key[2] == "R4":
        res[h] = f"R4 with offset {key[4:6]} (no rule for it)"
    elif key[2] == "C4":
        sy = S.parse(v)[2]
        ck = f"{key[1]}|{key[3]}|{key[4]}|{key[5]}|{ph}" + (f"|e{sy}" if sy < 2 else "")
        if ck in m.c4drv: res[h] = "C4: c4drv key present (other branch fails)"
        else:
            others = [k for k in m.c4drv if k.split("|")[:4] == ck.split("|")[:4]]
            res[h] = f"C4: no c4drv entry for (buffer, wire, dx, dy, phase{', edge row' if sy < 2 else ''}); " + ("key priced at other phases" if others else "key never priced")
    else: res[h] = "other kind"
    res[h] += f" | dx,dy={key[4:6]}"
json.dump(res, open("/home/kalle/claude-c10lp-workdir/edge-run/notpriced.json", "w"), indent=0)
for a in ("corner", "row Y20", "interior (control)"):
    c = collections.Counter(res[h].split(" | ")[0] for h in res if d[h]["area"] == a)
    print("==", a, sum(c.values()))
    for k, n in c.most_common(): print(f"  {n:5d} {k}")
    c2 = collections.Counter(res[h].split(" | ")[1] + " " + d[h]["kind"] for h in res if d[h]["area"] == a)
    print("   offsets:", dict(c2.most_common(8)))
