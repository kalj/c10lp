# read a yosys sim VCD: value changes of the top's outputs and a few internal signals (time in clock cycles)
import sys, re
f, want = sys.argv[1], sys.argv[2:]
ids, scope, t, out = {}, [], 0, {}
for ln in open(f):
    ln = ln.strip()
    if ln.startswith("$scope"): scope.append(ln.split()[2])
    elif ln.startswith("$upscope"): scope.pop()
    elif ln.startswith("$var"):
        p = ln.split(); name = ".".join(scope[1:] + [p[4]])
        if name in want: ids[p[3]] = name
    elif ln.startswith("#"): t = int(ln[1:])
    elif ids:
        m = re.match(r"^b?([01xz]+)\s*(\S+)$", ln) if ln.startswith("b") else re.match(r"^([01xz])(\S+)$", ln)
        if m and m.group(2) in ids: out.setdefault(ids[m.group(2)], []).append((t, m.group(1)))
for k in want:
    v = out.get(k, [])
    print(k, len(v), "changes; first", v[:4], "last", v[-2:])
