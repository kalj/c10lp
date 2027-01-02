# checkerfaults.py N WORKDIR, from a checkout of c10lp with out/pico2.v and out/pico2.json: N faults in the comparison circuit, the valid relations, flow/jointproof.py check()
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
    d=sim(Lx,A,n+10); res[kind,"accepted" if ok else "refused","differs in simulation" if d is not None else "no difference seen"]+=1
    if ok and d is not None: wrong.append(n); say("*** WRONGLY ACCEPTED",n,kind,d)
    if n%20==19: say(n+1,dict(collections.Counter((k[1],k[2]) for k in res.elements())))
say("RESULT, wrongly accepted:",wrong); [print(k,c) for k,c in sorted(res.items())]
