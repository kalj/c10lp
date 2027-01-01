import json,os,sys,collections,itertools,random
T=os.environ["CLAUDE_JOB_DIR"]+"/tmp/"; b=json.load(open(T+"mut0/secn.json"))["modules"]["gate"]
nm=collections.defaultdict(list)
for n,x in b["netnames"].items():
    for i,z in enumerate(x["bits"]): nm[z].append(n if len(x["bits"])==1 else f"{n}[{i}]")
drv={z:c for c in b["cells"].values() for p,bs in c["connections"].items() if c["port_directions"][p]=="output" for z in bs}
def ev(z,v):
    if z in("0","1"): return int(z)
    if z in v: return v[z]
    c=drv[z]; i=sum(ev(q,v)<<k for k,q in enumerate(c["connections"]["B"])); v[z]=r=int(c["connections"]["A"][i]); return r
def leaves(S):
    out,seen,st=set(),set(),list(S)
    while st:
        z=st.pop()
        if isinstance(z,str) or z in seen: continue
        seen.add(z); c=drv.get(z)
        if c is None or c["type"]!="$shiftx": out.add(z)
        else: st+=c["connections"]["B"]
    return sorted(out)
best=lambda z: min(nm[z],key=lambda n:(("$" in n),len(n))) if nm[z] else str(z)
for s in sys.argv[1:]:
    m=json.load(open(f"{T}mut{s}/secn.json"))["modules"]["gate"]
    n,t=next((n,c) for n,c in m["cells"].items() if c["type"]=="$shiftx" and c["connections"]["A"]!=b["cells"][n]["connections"]["A"])
    A,B=t["connections"]["A"],b["cells"][n]["connections"]["A"]; e=next(i for i in range(len(A)) if A[i]!=B[i]); S=t["connections"]["B"]; L=leaves(S)
    print("==",s,n[:80],"entry",e,"table",''.join(B[::-1]),"registers",len(L)); print("  inputs:",[best(z)[:60] for z in S]); print("  fed by:",[best(z)[:34] for z in L])
    full=len(L)<=18; it=itertools.product((0,1),repeat=len(L)) if full else ([random.getrandbits(1) for _ in L] for _ in range(200000))
    N=h=0; one=collections.Counter()
    for x in it:
        v=dict(zip(L,x)); N+=1
        if sum(ev(q,v)<<k for k,q in enumerate(S))==e:
            h+=1
            for z,y in zip(L,x): one[z]+=y
    print("  combinations",N,"all" if full else "sampled","| reach the entry",h)
    if h: print("  always 1:",[best(z) for z in L if one[z]==h],"always 0:",[best(z) for z in L if one[z]==0])
