"""hold-run/rcfbranches.py LIST OUT.json: every branch into an M9K port (dest atom altsyncram...) in the listed RCFs (ycheck work dirs), with
its full route (branch_point labels followed back), the design, the port, and whether the fit report has 170086 for that signal."""
import sys, re, json, os, collections
out = []
for f in open(sys.argv[1]).read().split():
    d = os.path.dirname(f); fit = os.path.join(d, "output_files", "fuzz.fit.rpt")
    dropped = set(re.findall(r'Warning \(170086\): Routing constraint for signal "([^"]+)"', open(fit, errors="replace").read())) if os.path.exists(fit) else set()
    design = re.search(r"ycheck_([a-z0-9]+)_", d); design = design[1] if design else d
    if not os.path.exists(f): continue
    sig, labels, cur = None, {}, []
    for ln in open(f, errors="replace"):
        s = ln.strip().rstrip(";")
        if s.startswith("signal_name"): sig = s.split("=")[1].split("{")[0].strip(); labels, cur = {}, []; continue
        if s == "}" or s == "": cur = []; continue
        if s.startswith("branch_point"): cur = list(labels[s.split("=")[1].strip()]); continue
        if s.startswith("label"):
            lab, node = [x.strip() for x in s.split("=")[1].split(",")]; cur.append(node); labels[lab] = list(cur); continue
        if s.startswith("dest"):
            m = re.match(r"dest = \( ([^,]+), ([^ )]+) \)", s)
            if m and m[1].startswith("altsyncram"):
                out.append({"design": design, "dir": d, "signal": sig, "port": m[2], "route": list(cur), "dropped": sig in dropped})
            continue
        if re.match(r"[A-Z0-9_]+:X\d+Y\d+S\d+I\d+$", s): cur.append(s)
json.dump(out, open(sys.argv[2], "w"))
c = collections.Counter((re.sub(r"\[\d+\]", "", r["port"]), r["dropped"]) for r in out)
print(len(out), "branches into M9K ports;", dict(sorted(c.items())))
