import sys,os,subprocess
sys.argv=["x"]; exec(open(os.environ["CLAUDE_JOB_DIR"]+"/tmp/whymut.py").read())
m=json.load(open(f"{T}mut121/secn.json"))["modules"]["gate"]
n,t=next((n,c) for n,c in m["cells"].items() if c["type"]=="$shiftx" and c["connections"]["A"]!=b["cells"][n]["connections"]["A"])
S=t["connections"]["B"]; y=t["connections"]["Y"][0]
k,c=next((k,c) for k,c in b["cells"].items() if c["type"]=="$shiftx" and y in c["connections"]["B"]); oth=[q for q in c["connections"]["B"] if q!=y]
L=leaves(S+oth); order=[];seen=set()
def topo(z):
    if isinstance(z,str) or z in seen or z in L: return
    seen.add(z)
    for q in drv[z]["connections"]["B"]: topo(q)
    order.append(z)
for z in S+oth: topo(z)
N=lambda z: f"1'b{z}" if isinstance(z,str) else f"n{z}"
def mod(cond): 
    o=["module t("+",".join("input n%d"%z for z in L)+",output bad);"]
    for z in order:
        d=drv[z]["connections"]; o.append(f"wire n{z}; wire [{len(d['A'])-1}:0] t{z}={len(d['A'])}'b{''.join(d['A'][::-1])}; assign n{z}=t{z}[{{{','.join(N(q) for q in d['B'][::-1])}}}];")
    return "\n".join(o+[f"assign bad={cond};","endmodule"])
hit="({"+",".join(N(q) for q in S[::-1])+"}==6)"; rest="&".join(N(q) for q in oth)
show=[(z,best(z)) for z in L]; print("registers",len(L))
for name,cond in (("entry reached",hit),("others all 1",rest),("both",hit+"&"+rest)):
    open(T+"s121.v","w").write(mod(cond)); r=subprocess.run(["yosys","-p",f"read_verilog {T}s121.v; proc; opt; sat -set bad 1 -show-inputs t"],capture_output=True,text=True).stdout
    print(name,"->","possible" if "model found" in r and "no model found" not in r else "IMPOSSIBLE" if "no model found" in r else r[-300:])
    if name=="both" and "no model found" not in r:
        for l in r.split("\n"):
            p=l.split()
            if len(p)>2 and p[0].startswith("\\n"): print("   ",best(int(p[0][2:])),p[-1])
