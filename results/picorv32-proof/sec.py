import json,sys,subprocess,os,time,re
td=sys.argv[1]; d=json.load(open(f"{td}/b.json")); G,T=d["modules"]["gold"],d["modules"]["gate"]
k=sum(1 for p in G["ports"] if p.startswith("dcin_")); W=lambda b:[b]
for j in range(k):
    for x in("ports","netnames"): T[x].pop(f"dcin_{j}",None)
    T["ports"][f"dcch_{j}"]={"direction":"output","bits":T["netnames"][f"dcch_{j}"]["bits"]}
bit=10; P={}; top={"attributes":{},"ports":{},"cells":{},"netnames":{}}; con={"gold":{},"gate":{}}
def new(n):
    global bit
    r=list(range(bit,bit+n)); bit+=n; return r
for side,m in(("gold",G),("gate",T)):
    for p,x in m["ports"].items():
        if x["direction"]=="input" and not p.startswith("dcin_"):
            if p not in P: P[p]=new(len(x["bits"])); top["ports"][p]={"direction":"input","bits":P[p]}; top["netnames"][p]={"hide_name":0,"bits":P[p],"attributes":{}}
            con[side][p]=P[p]
        elif x["direction"]!="input": con[side][p]=new(len(x["bits"]))
for j in range(k): con["gold"][f"dcin_{j}"]=con["gate"][f"dcch_{j}"]
n=0
for p in G["ports"]:
    if G["ports"][p]["direction"]=="input": continue
    assert p in con["gate"],p; w=len(con["gold"][p]); assert w==len(con["gate"][p]); y=new(w)
    top["cells"][f"ux_{n}"]=dict(hide_name=0,type="$xor",parameters={q:format(w if "WIDTH" in q else 0,"032b") for q in("A_SIGNED","B_SIGNED","A_WIDTH","B_WIDTH","Y_WIDTH")},attributes={},port_directions={"A":"input","B":"input","Y":"output"},connections={"A":con["gold"][p],"B":con["gate"][p],"Y":y})
    top["ports"][f"diff_{p}"]={"direction":"output","bits":y}; top["netnames"][f"diff_{p}"]={"hide_name":0,"bits":y,"attributes":{}}; n+=1
ex=set(con["gate"])-set(G["ports"])-{f"dcch_{j}" for j in range(k)}; print(n,"outputs compared;",k,"don't-care signals; only in gate:",ex)
for s,m in(("gold",G),("gate",T)): top["cells"][f"u_{s}"]=dict(hide_name=0,type=s,parameters={},attributes={},port_directions={p:x["direction"] for p,x in m["ports"].items()},connections=con[s])
d["modules"]["top"]=top; json.dump(d,open(f"{td}/sec.json","w"))
p=subprocess.run(["yosys","-p",f"read_json {td}/sec.json; hierarchy -check -top top; flatten; async2sync; techmap; opt_clean; dfflegalize -cell $_DFF_P_ 0; techmap; opt_clean; abc -g AND; techmap; opt_clean; setundef -init -zero; write_aiger -zinit -symbols {td}/sec.aig"],capture_output=True,text=True)
if p.returncode: print((p.stdout+p.stderr)[-700:]); raise SystemExit
raw=open(f"{td}/sec.aig","rb").read(); sy=dict(re.findall(r"^o(\d+) (\S+)$",raw[-400000:].decode("latin1"),re.M))
for cmd in sys.argv[2:]:
    t=time.time(); q=subprocess.run(["yosys-abc","-c",f"read_aiger {td}/sec.aig; print_stats; {cmd}"],capture_output=True,text=True,timeout=500).stdout
    q=re.sub(r"\x1b\[[0-9;]*m","",q); bad=re.findall(r"Output\s+(\d+) was asserted in frame\s+(\d+)",q)
    print("==",cmd,round(time.time()-t,1),"s"); print("\n".join(l[-160:] for l in q.strip().split("\n")[-9:])); print("asserted:",[(sy.get(a),b) for a,b in bad][:12])
