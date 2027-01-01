# don't-care bits of gold take the value gate has at the same place.  usage: dc.py load.txt outdir
import json,sys,subprocess,os,re,collections,time
load=open(sys.argv[1]).read().rstrip().rstrip(";"); td=sys.argv[2]; os.makedirs(td,exist_ok=True)
def ys(cmd,t=600,check=True):
    p=subprocess.run(["yosys","-p",cmd],capture_output=True,text=True,timeout=t)
    if check and p.returncode: print(p.stdout[-1500:],p.stderr[-800:]); raise SystemExit(1)
    return p.stdout
ys(f"{load}; write_json {td}/a.json")
d=json.load(open(f"{td}/a.json")); gold,gate=d["modules"]["gold"],d["modules"]["gate"]
pub=lambda m:{f"{n}[{i+x.get('offset',0)}]" if len(x["bits"])>1 or "[" not in n else n:b for n,x in m["netnames"].items() if not x["hide_name"] and not n.startswith("$") for i,b in enumerate(x["bits"])}
GP={}   # name -> gate bit
for n,x in gate["netnames"].items():
    if not x["hide_name"]:
        for i,b in enumerate(x["bits"]): GP[n,i if len(x["bits"])>1 else 0]=b
names=collections.defaultdict(list)
for n,x in gold["netnames"].items():
    if not x["hide_name"]:
        for i,b in enumerate(x["bits"]): names[b].append((n,i if len(x["bits"])>1 else 0))
Dof={}
for c in gate["cells"].values():
    if "dff" in c["type"].lower() or "DFF" in c["type"]:
        for q,dd in zip(c["connections"]["Q"],c["connections"]["D"]): Dof[q]=dd
use=collections.defaultdict(list)
for cn,c in gold["cells"].items():
    for p,bs in c["connections"].items():
        if c["port_directions"][p]=="input":
            for i,b in enumerate(bs): use[b].append((cn,p,i))
def out_of(cn,p,i):
    c=gold["cells"][cn]; t=c["type"]
    if t in("$mux","$pmux","$_MUX_") and p in "AB":
        w=len(c["connections"]["Y"]); return c["connections"]["Y"][i%w]
    return None
def choose(cn,p,i,depth=0):
    """gate bit for the don't-care read at this input"""
    c=gold["cells"][cn]
    if "dff" in c["type"].lower() and p=="D":
        for nm in names.get(c["connections"]["Q"][i],[]):
            if nm in GP and GP[nm] in Dof: return Dof[GP[nm]]
        return None
    y=out_of(cn,p,i)
    if y is None or depth>60: return None
    for nm in names.get(y,[]):
        if nm in GP: return GP[nm]
    for u in use[y]:
        r=choose(*u,depth+1)
        if r is not None: return r
    return None
top=max(b for m in(gold,gate) for x in m["netnames"].values() for b in x["bits"] if isinstance(b,int))+1000
k=0; miss=collections.Counter(); hit=collections.Counter(); ch={}
for cn,c in gold["cells"].items():
    for p,bs in c["connections"].items():
        if c["port_directions"][p]!="input": continue
        for i,b in enumerate(bs):
            if b in("x","z"):
                g=choose(cn,p,i)
                if g is None: miss[c["type"],p]+=1; bs[i]="0"; continue
                hit[c["type"],p]+=1
                if g in("0","1","x"): bs[i]=g if g!="x" else "0"; continue
                if g not in ch:
                    ch[g]=k; top+=1; nb=top; c2=f"dcin_{k}"
                    for m in(gold,gate):
                        m["ports"][c2]={"direction":"input","bits":[nb]}; m["netnames"][c2]={"hide_name":0,"bits":[nb],"attributes":{}}
                    gate["netnames"][f"dcch_{k}"]={"hide_name":0,"bits":[g],"attributes":{}}; ch[g]=(k,nb); k+=1
                bs[i]=ch[g][1]
print("don't-care inputs: matched",dict(hit),"| not matched",dict(miss),"|",k,"signals of the netlist")
json.dump(d,open(f"{td}/b.json","w"))
ys(f"read_json {td}/b.json; techmap t:$pmux; opt_clean; equiv_make gold gate equiv; hierarchy -top equiv; write_json {td}/c.json")
e=json.load(open(f"{td}/c.json")); m=e["modules"]["equiv"]; sub={}
nn=m["netnames"]; miss2=0
for j in range(k):
    o=next((nn[x] for x in(f"dcch_{j}_gate",f"dcch_{j}") if x in nn),None); ip=nn.get(f"dcin_{j}") or nn.get(f"dcin_{j}_gold")
    if o is None or f"dcin_{j}" not in m["ports"]: miss2+=1; continue
    sub[m["ports"][f"dcin_{j}"]["bits"][0]]=o["bits"][0]; del m["ports"][f"dcin_{j}"]
for c in m["cells"].values():
    for p,bs in c["connections"].items():
        if c["port_directions"][p]=="input": c["connections"][p]=[sub.get(b,b) for b in bs]
for j in range(k):
    for x in(f"dcin_{j}",f"dcin_{j}_gold",f"dcin_{j}_gate"): nn.pop(x,None)
sb={}
for c in m["cells"].values():
    if c["type"]=="$equiv":
        for p in "AB":
            if isinstance(c["connections"][p][0],int): sb.setdefault(c["connections"][p][0],c["connections"]["Y"][0])
for c in m["cells"].values():
    if c["type"]!="$equiv":
        for p,bs in c["connections"].items():
            if c["port_directions"][p]=="input": c["connections"][p]=[sb.get(b,b) for b in bs]
print("connected",len(sub),"lost",miss2); json.dump({"modules":{"equiv":m}},open(f"{td}/d.json","w"))
for cmd in sys.argv[3:]:
    t=time.time()
    try: o=ys(f"read_json {td}/d.json; hierarchy -top equiv; async2sync; {cmd}; equiv_status",t=400)
    except subprocess.TimeoutExpired: print(cmd,": out of time"); continue
    tail=o[o.rfind("Executing EQUIV_STATUS"):]; u=re.findall(r"Unproven \$equiv \S+ (\S+)",tail)
    print(round(time.time()-t),"s",cmd,re.findall(r"Of those.*",tail)[:1],len(u),collections.Counter(re.sub(r"\[\d+\]|\d+","#",x) for x in u).most_common(20))
