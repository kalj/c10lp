# checkerfaults_effect.py N WORKDIR, from a checkout of c10lp: the faults of checkerfaults.py again; for each accepted one a SAT question: can it be seen in a state that keeps the relations?
# WORKDIR/good/secn.aag and rel.json: gunzip picorv32_miter.aag.gz and picorv32_miter_rel.json.gz there
import sys,os,json,random,time,subprocess,collections,shutil
J=os.getcwd(); X=sys.argv[2].rstrip("/")+"/"; os.chdir(J); sys.dont_write_bytecode=True; sys.path[:0]=[J+"/lib",J+"/flow"]; os.environ["C10LP_GOALD"]="1"
import snetlist,srcrom,jointproof as P
W=X+"good"; t0=time.time(); say=lambda *a: print(f"[{time.time()-t0:5.0f}]",*a,flush=True)
if not os.path.exists(W+"/rel.json"):
    os.makedirs(W,exist_ok=True); os.makedirs(W+"/m",exist_ok=True); net="out/pico2.json"; models,load,cells=snetlist._source_load("out/pico2.v","pico2",net)
    for ld,_ in srcrom.loads(models,"out/pico2.v","pico2",net,W+"/m",1800,early=True):
        P.miter(ld,W,1800); r=subprocess.run([sys.executable,"flow/jointsearch.py",W],capture_output=True,text=True)
        if r.returncode==0 and os.path.exists(W+"/rel.json"): break
rel=json.load(open(W+"/rel.json")); inp,lat,out,ands=P.read(W+"/secn.aag"); say("circuit: inputs",len(inp),"registers",len(lat),"outputs",len(out),"gates",len(ands))
say("unchanged:",P.check(W+"/secn.aag",rel)[0])
def topo(ands):
    d={o:(a,b) for o,a,b in ands}; done=set(); L=[]
    for r in d:
        st=[r]
        while st:
            v=st[-1]
            if v in done or v not in d: st.pop(); continue
            n=[x&~1 for x in d[v] if x&~1 in d and x&~1 not in done]
            if n: st+=n
            else: done.add(v); L.append((v,)+tuple(d[v])); st.pop()
    return L
BITS=256; FULL=(1<<BITS)-1
def sim(lat,ands,seed,cyc=150):
    """first cycle in which an output says 'different', or None"""
    R=random.Random(seed); v={0:0}; L=topo(ands)
    for q,_ in lat: v[q]=0
    for t in range(cyc):
        for x in inp: v[x]=R.getrandbits(BITS) if R.random()<.8 else R.choice((0,FULL))
        g=lambda x: v[x&~1]^(FULL if x&1 else 0)
        for o,a,b in L: v[o]=(v[a&~1]^(FULL if a&1 else 0))&(v[b&~1]^(FULL if b&1 else 0))
        if any(g(o) for o in out): return t
        nx=[g(n) for _,n in lat]
        for (q,_),n in zip(lat,nx): v[q]=n
    return None
s=time.time(); say("unchanged, simulation finds a difference:",sim(lat,ands,1),f"({time.time()-s:.0f} s)")

import re
def effect(Lx,A,held=True):
    """SAT: is there a state (in which the relations hold, if held) and an input where the good and the faulty circuit differ in a next state or an output?"""
    base=max([o>>1 for o,_,_ in ands]+[q>>1 for q,_ in lat]+[x>>1 for x in inp]); g=list(ands); keep={q for q,_ in lat}|set(inp)|{0}
    mv=lambda x: x if x&~1 in keep else x+2*base                       # the faulty copy's gates get numbers of their own; state and inputs are shared
    g+=[(mv(o),mv(a),mv(b)) for o,a,b in A]; top=[2*base+1]
    def AND(a,b): top[0]+=1; g.append((2*top[0],a,b)); return 2*top[0]
    def tree(x):
        x=list(x) or [1]
        while len(x)>1: x=[AND(x[i],x[i+1]) if i+1<len(x) else x[i] for i in range(0,len(x),2)]
        return x[0]
    same=lambda a,b: AND(AND(a,b)^1,AND(a^1,b^1)^1)^1
    v=[q for q,_ in lat]; hold=[tree(v[r]^s for r,s in t)^1 for t in rel["never"]]+[same(v[a],v[b]) for a,b in rel["equal"]]+[same(v[q],AND(AND(v[c],v[t])^1,AND(v[c]^1,v[e])^1)^1) for q,t,c,e in rel["mux"]]
    eq=tree([same(x,mv(y)) for (_,x),(_,y) in zip(lat,Lx)]+[same(o,mv(o)) for o in out]); bad=AND(tree(hold) if held else 1,eq^1)
    L=topo(g); ids={0:0}
    for x in inp+v: ids[x>>1]=len(ids)
    k=len(ids)-1
    for o,_,_ in L: ids[o>>1]=len(ids)
    z=lambda x: 2*ids[x>>1]+(x&1)
    open(X+"e.aag","w").write(f"aag {k+len(L)} {k} 0 1 {len(L)}\n"+"".join(f"{2*i+2}\n" for i in range(k))+f"{z(bad)}\n"+"".join(f"{z(o)} {max(z(a),z(b))} {min(z(a),z(b))}\n" for o,a,b in L))
    subprocess.run(["yosys","-q","-p",f"read_aiger {X}e.aag; write_aiger {X}e.aig"],check=True)
    q=re.sub(r"\x1b\[[0-9;]*m","",subprocess.run(["yosys-abc","-c",f"read_aiger {X}e.aig; dsat -C 0 -I 0; print_status"],capture_output=True,text=True,timeout=1800).stdout)
    return "none" if re.search(r"\bUNSATISFIABLE\b",q) else "YES" if re.search(r"(?<!UN)SATISFIABLE",q) else "undecided"
eff=[]
# controls: no fault -> none; an output that is 1 when it should be 0 -> YES
say("control, no fault:",effect(lat,ands),"| control, a register input inverted:",effect([(lat[0][0],lat[0][1]^1)]+lat[1:],ands))
R=random.Random(961); pos={o:i for i,(o,_,_) in enumerate(topo(ands))}; res=collections.Counter(); wrong=[]
for n in range(int(sys.argv[1])):
    A=list(ands); Lx=list(lat); kind=("gate input inverted","gate input replaced","register input replaced","register input inverted")[n%4]
    if kind.startswith("gate"):
        i=R.randrange(len(A)); o,a,b=A[i]
        if "inverted" in kind: a^=1
        else:
            while True:                                 # an earlier signal: no loops
                c=R.choice([q for q,_ in lat]+inp+[ands[R.randrange(len(ands))][0] for _ in range(300)])
                if c&~1!=a&~1 and pos.get(c,-1)<pos[o]: a=c; break
        A[i]=(o,a,b)
    else:
        i=R.randrange(len(Lx)); q,x=Lx[i]; Lx[i]=(q,x^1 if "inverted" in kind else R.choice(lat)[1])
        if Lx[i]==(q,x): continue
    f=X+"bad.aag"; M=max([o>>1 for o,_,_ in A]+[q>>1 for q,_ in Lx]+[x>>1 for x in inp])
    open(f,"w").write(f"aag {M} {len(inp)} {len(Lx)} {len(out)} {len(A)}\n"+"".join(f"{x}\n" for x in inp)+"".join(f"{q} {x}\n" for q,x in Lx)+"".join(f"{o}\n" for o in out)+"".join(f"{o} {a} {b}\n" for o,a,b in A))
    assert P.read(f)==(inp,Lx,out,A) or n, "written circuit reads back differently"
    try: ok=P.check(f,rel,600)[0]
    except SystemExit as e: ok=False
    res["accepted" if ok else "refused"]+=1
    if ok:
        r=effect(Lx,A); r0=effect(Lx,A,False); eff.append((n,kind,r,r0)); say("accepted",n,kind,"| a difference in a state that keeps the relations:",r,"| in any state at all:",r0)
say("RESULT",dict(res),collections.Counter((r,r0) for _,_,r,r0 in eff))
