# SPDX-License-Identifier: GPL-3.0-or-later
"""The search of flow/jointproof.py: relations between the registers of a sequential miter.  NOT trusted: flow/jointproof.py checks what it finds.
  jointsearch.py DIR [CYCLES]     DIR/secn.aag -> DIR/rel.json
Registers that are constant, equal, or related two by two in simulation, in some state too; then those that a clock step can break are dropped until the
rest keeps itself.  The state registers are found by PicoRV32's names, and its instruction word gets random programs; other designs get the plain relations."""
import sys,random,subprocess,re,time,collections,os
td=sys.argv[1]; CYC=int(sys.argv[2]) if len(sys.argv)>2 else 1500; W=256; FULL=(1<<W)-1; random.seed(3); t0=time.time()
L=open(f"{td}/secn.aag").read().split("\n"); mx,ni,nl,no,na=map(int,L[0].split()[1:6]); p=1
I=[int(x) for x in L[p:p+ni]]; p+=ni; Q=[tuple(map(int,x.split()))[:3] for x in L[p:p+nl]]; p+=nl; O=[int(x) for x in L[p:p+no]]; p+=no; A=[tuple(map(int,x.split())) for x in L[p:p+na]]; p+=na
assert all(len(q)==2 or q[2]==0 for q in Q); Q=[q[:2] for q in Q]; sym={}; AL=collections.defaultdict(dict)
for l in L[p:]:
    m_=re.match(r"([ilo])(\d+) (.*)",l)
    if m_:
        z=m_[3].split(); sym[m_[1]+m_[2]]=min(z,key=lambda q:("$" in q,len(q)))
        if m_[1]=="l":
            for q in z:
                w=re.fullmatch(r"u_(gold|gate)\.(.*)",q)
                if w: AL[w[1]][w[2]]=int(m_[2])
SIDE={j:k for k,v in AL.items() for j in v.values()}
def words():
    w=[]
    for _ in range(W):
        op=random.choice([0x13]*4+[0x33]*5+[0x03]*2+[0x23]*2+[0x63]*4+[0x6f,0x67,0x37,0x17]); x=random.getrandbits(32)&~0x7f|op
        if op==0x33 or op==0x13 and (x>>12)&3==1: x&=~0xfe000000
        if random.random()<.5: x&=~((3<<10)|(3<<18)|(3<<23)) if op!=0x13 else ~((3<<10)|(3<<18))
        if random.random()<.08: x=random.getrandbits(32)
        for i,g in ((31,6),(29,6),(26,6),(28,27),(30,27),(17,16)): x=x&~(1<<i)|((x>>g&1)<<i)
        w.append(x)
    return [sum((x>>i&1)<<k for k,x in enumerate(w)) for i in range(32)]
INS=next((AL["gold"][q] for q in ("instr","cpu.mem_instr","cpu.dbg_mem_instr") if q in AL["gold"]),None)
CPU=INS is not None and all(f"rdat[{i}]" in AL[q] for q in ("gold","gate") for i in range(32))
RD=[(AL["gold"][f"rdat[{i}]"],AL["gate"][f"rdat[{i}]"]) for i in range(32)] if CPU else []
REAL=int(os.environ.get("REAL","0"))
A.sort(); print(ni,"inputs",nl,"registers",no,"outputs",na,"ANDs; symbols",len(sym),flush=True)
# order
done=set([0])|{i>>1 for i in I}|{q[0]>>1 for q in Q}; order=[]; d={a[0]>>1:a for a in A}
def visit(v):
    st=[v]
    while st:
        x=st[-1]
        if x in done: st.pop(); continue
        a=d[x]; n=[y>>1 for y in a[1:] if y>>1 not in done]
        if n: st+=n
        else: done.add(x); order.append(a); st.pop()
for a in A: visit(a[0]>>1)
val=[0]*(mx+1)
def lit(x): return val[x>>1]^(FULL if x&1 else 0)
seen1=[0]*nl; hist=[]; states=[]
S=[0]*nl; fails=0
for c in range(CYC):
    for i in I: val[i>>1]=random.getrandbits(W)
    for (q,_),s in zip(Q,S): val[q>>1]=s
    for o,a,b in order: val[o>>1]=lit(a)&lit(b)
    if any(lit(o) for o in O): fails+=1
    states.append(S); N_=[lit(n) for _,n in Q]
    if CPU and c>=REAL:                                         # from here on any program with this netlist's shared bits, in place of the built-in one
        ins=S[INS]
        for (g_,t_),w_ in zip(RD,words()): N_[g_]=N_[t_]=(w_&ins)|(N_[g_]&~ins&FULL)
    S=N_
print("simulated",CYC,"x",W,"cycles; cycles with a difference:",fails,round(time.time()-t0),"s",flush=True)
sig=[0]*nl
pick=sorted(set(range(0,60))|set(random.sample(range(CYC),min(CYC,900))))
for j in range(nl):
    v=0
    for k in pick: v=(v<<W)|states[k][j]
    sig[j]=v
ALL=(1<<(W*len(pick)))-1
rep={}; cls={}; const=[]; eqs=[]
for j in range(nl):
    if sig[j]==0: const.append(j); continue
    if sig[j] in cls: eqs.append((j,cls[sig[j]]))
    else: cls[sig[j]]=j
R=sorted(cls.values()); print("always 0:",len(const),"equal pairs:",len(eqs),"independent registers:",len(R),flush=True)
imp=[]
for x in range(len(R)):
    a=sig[R[x]]; na_=ALL^a
    for y in range(x+1,len(R)):
        b=sig[R[y]]
        if a&b==0: imp.append((R[x],0,R[y],0))                      # never both 1
        elif a&(ALL^b)==0: imp.append((R[x],0,R[y],1))              # a -> b
        elif na_&b==0: imp.append((R[x],1,R[y],0))                  # b -> a
print("relations that held in simulation:",len(imp),round(time.time()-t0),"s",flush=True)
import json
_sz=collections.Counter(cls[sig[j]] for j in range(nl) if sig[j])
lone=[j for j in R if _sz[j]==1]; gq=[j for j in lone if "read_register_q" in sym.get(f"l{j}","")]; rd_=[j for j in lone if "RD_DATA" in sym.get(f"l{j}","")]; rest=[j for j in lone if j not in gq and j not in rd_]
print("without a partner:",len(lone),"| read bits",len(gq),"| RAM bits",len(rd_),"| others",[sym.get(f"l{j}","?")[:60] for j in rest if not re.search("cpuregs",sym.get(f"l{j}",""))][:12],len(rest),flush=True)
DEF={}
for g in gq:
    for r_ in rd_:
        df=sig[g]^sig[r_]
        if bin(df).count("1")*3>W*len(pick): continue
        for m_ in rest:
            if df&(ALL^sig[m_]): continue
            for b_ in rest:
                if b_!=m_ and (sig[g]^sig[b_])&sig[m_]==0: DEF.setdefault(g,(r_,m_,0,b_))
print("bypass forms for",len(DEF),"of",len(gq),flush=True)
assert all(len(h)==4 and h[2]==0 for h in DEF.values())
# bits named by a definition must be registers of their own
assert all(j in R for g,h in DEF.items() for j in (g,h[0],h[1],h[3])), "definition on a merged register"
for g,(r_,m_,_p,b_) in DEF.items(): assert (sig[g]^((sig[m_]&sig[b_])|((ALL^sig[m_])&sig[r_])))==0
def step(const,eqs,imp,prove):
    """AIG of one step under all the assumptions; returns the failed items of `prove`"""
    sub={q>>1:None for q,_ in Q}; n=[0]; G=[]; inp=[]
    def new(): n[0]+=1; return 2*n[0]
    mp={0:0}
    for i in I: mp[i>>1]=new(); inp.append(mp[i>>1])
    cs=set(const); eq=dict(eqs)
    for j,(q,_) in enumerate(Q):
        if j not in cs and j not in eq and j not in DEF: mp[q>>1]=new(); inp.append(mp[q>>1])
    for j,(q,_) in enumerate(Q):
        if j in cs: mp[q>>1]=0
        elif j in eq: mp[q>>1]=mp[Q[eq[j]][0]>>1]
    def AND(a,b):
        if a>b: a,b=b,a
        if a==0 or a==b^1: return 0
        if a==1 or a==b: return b
        k=(a,b)
        if k not in H: o=new(); G.append((o,a,b)); H[k]=o
        return H[k]
    H={}; MUX=lambda c,x,y: AND(AND(c,x)^1,AND(c^1,y)^1)^1
    for g,(r_,f_,_p,b_) in DEF.items(): mp[Q[g][0]>>1]=MUX(mp[Q[f_][0]>>1],mp[Q[b_][0]>>1],mp[Q[r_][0]>>1])
    for j in eq:
        if eq[j] in DEF: mp[Q[j][0]>>1]=mp[Q[eq[j]][0]>>1]
    m=lambda x: mp[x>>1]^(x&1)
    for o,a,b in order: mp[o>>1]=AND(m(a),m(b))
    now=lambda j,s: m(Q[j][0])^s; nxt=lambda j,s: m(Q[j][1])^s
    def CJ(f,t):
        o=1
        for j,q in t: o=AND(o,f(j,q))
        return o
    sn={}; sx={}
    def SN(t):
        if t not in sn: sn[t]=CJ(now,t)
        return sn[t]
    def SX(t):
        if t not in sx: sx[t]=CJ(nxt,t)
        return sx[t]
    vio=[AND(now(a,sa),now(b,sb)) for a,sa,b,sb in imp]+[AND(SN(s_),AND(now(a,sa),now(b,sb))) for s_,a,sa,b,sb in tri]
    def ALLOF(x):
        o=1
        for j,q in x: o=AND(o,now(j,q))
        return o
    vio+=[ALLOF(x) for x in wide]
    while len(vio)>1: vio=[AND(vio[i]^1,vio[i+1]^1)^1 if i+1<len(vio) else vio[i] for i in range(0,len(vio),2)]
    C=(vio[0]^1) if vio else 1
    XOR=lambda a,b: AND(AND(a,b)^1,AND(a^1,b^1)^1)
    out=[]
    for kind,it in prove:
        if kind=="const": z=nxt(it,0)
        elif kind=="eq": z=XOR(nxt(it[0],0),nxt(it[1],0))
        elif kind=="def": r_,f_,_p,b_=DEF[it]; z=XOR(nxt(it,0),MUX(nxt(f_,0),nxt(b_,0),nxt(r_,0)))
        elif kind=="tri": z=AND(SX(it[0]),AND(nxt(it[1],it[2]),nxt(it[3],it[4])))
        elif kind=="wide":
            z=1
            for j,q in it: z=AND(z,nxt(j,q))
        elif kind=="imp": z=AND(nxt(it[0],it[1]),nxt(it[2],it[3]))
        else: z=m(O[it])
        out.append(AND(C,z))
    f=f"{td}/h_{os.getpid()}.aag"; idx=[i for i,z in enumerate(out) if z!=0]
    if not idx: return []
    # renumber: inputs first
    nm={x>>1:i+1 for i,x in enumerate(inp)}
    for o,_,_ in G: nm[o>>1]=len(nm)+1
    nm[0]=0; z=lambda x: 2*nm[x>>1]+(x&1)
    with open(f,"w") as h:
        h.write(f"aag {len(nm)-1} {len(inp)} 0 {len(idx)} {len(G)}\n"+"".join(f"{z(x)}\n" for x in inp)+"".join(f"{z(out[i])}\n" for i in idx)+"".join(f"{z(o)} {max(z(a),z(b))} {min(z(a),z(b))}\n" for o,a,b in G))
    b=f[:-4]+".aig"; yy=subprocess.run(["yosys","-q","-p",f"read_aiger {f}; write_aiger {b}"],capture_output=True,text=True) if not os.path.exists("/usr/bin/aigtoaig") else subprocess.run(["aigtoaig",f,b],capture_output=True,text=True)
    if yy.returncode: print("convert:",yy.stderr[-300:]); raise SystemExit
    q=subprocess.run(["yosys-abc","-c",f"read_aiger {b}; pdr -a -T 400; print_status"],capture_output=True,text=True).stdout
    bad={int(x) for x in re.findall(r"Output\s+(\d+) was asserted",q)}; pr=re.findall(r"All = (\d+)\. Proved = (\d+)\. Disproved = (\d+)\. Undecided = (\d+)",q)
    if not pr or int(pr[0][0])!=len(idx) or int(pr[0][2])!=len(bad): print("ABC:",pr,len(idx),len(bad),q[-300:]); raise SystemExit
    if int(pr[0][3]): print("undecided",pr[0]); raise SystemExit
    return [prove[idx[i]] for i in bad]
def rel(x,y):
    a,b=sig[x],sig[y]
    if a==b: return []
    if a==0 or b==0: return []
    if a&b==0: return [(x,0,y,0)]
    if a&(ALL^b)==0: return [(x,0,y,1)]
    if (ALL^a)&b==0: return [(x,1,y,0)]
    return []
ctl=[j for j in R if sig[j] and (j in lone and not re.search("cpuregs|RD_DATA",sym.get(f"l{j}",""))) or sig[j] and not re.search(r"reg_op|pcpi_rs|pc\[|rdata|cpuregs|imm|reg_out|alu_out|RD_DATA|rdat\[|rom\[|adr\[|addr|p[01]\[|wdata|next_pc|dbg_mem_w|ram\d",sym.get(f"l{j}",""))]
STB=[j for j in R if re.search(r"cpu_state|latched_stalu|latched_store|latched_branch|mem_do_|decoder_trigger|mem_state",sym.get(f"l{j}",""))]
STB=[j for j in STB if sig[j]]
by_=lambda q: [j for j in R if re.search(q,sym.get(f"l{j}",""))]
TRG=by_(r"\.decoder_trigger$"); PSE=by_(r"\.decoder_pseudo_trigger$"); print("trigger registers",len(TRG),len(PSE))
STT=[((j,0),) for j in STB+PSE]+[((j,0),(t,1)) for t in TRG for j in STB+PSE if j!=t]
def ssig(t):
    o=ALL
    for j,q in t: o&=sig[j]^(ALL if q else 0)
    return o
STT=[t for t in STT if ssig(t)]
pairs=set(imp); tri=[]
for s_ in STT:
    ss=ssig(s_); z=[j for j in ctl if j not in [q_[0] for q_ in s_]]
    lit_=[(j,p,sig[j]^(ALL if p else 0)) for j in z for p in (0,1)]
    lit_=[(j,p,v&ss) for j,p,v in lit_ if v&ss]
    for i_,(a,pa,va) in enumerate(lit_):
        for b,pb,vb in lit_[i_+1:]:
            if a!=b and va&vb==0 and (a,pa,b,pb) not in pairs and (b,pb,a,pa) not in pairs: tri.append((s_,a,pa,b,pb))
cs_=[j for j in R if re.search(r"cpu_state\[",sym.get(f"l{j}","")) and sig[j]]; RST=next((j for j in R if re.search(r"\.rc\[4\]$",sym.get(f"l{j}",""))),None)
wide=[((RST,0),)+tuple((j,1) for j in cs_)] if RST is not None and cs_ else []; t_=sig[RST] if wide else ALL
for j in cs_: t_&=ALL^sig[j]
print("one state bit is always set after reset:",t_==0,len(cs_)); wide=wide if t_==0 else []
n0_=len(wide); fl=[j for j in ctl if re.search(r"instr_|is_|latched|mem_do|trigger",sym.get(f"l{j}",""))]
for t in STT:
    ss=ssig(t)
    for P in fl:
        pv=sig[P]&ss
        if not pv or pv==ss: continue
        g=[j for j in fl if j!=P and sig[j]&ss and sig[j]&ss&(ALL^sig[P])==0]; o=0
        for j in g: o|=sig[j]
        if 2<=len(g)<=24 and pv&(ALL^o)==0: wide.append(t+((P,0),)+tuple((j,1) for j in g))
if len(R)<=40:                                          # a small design: every three registers
    L_=[(j,q,sig[j]^(ALL if q else 0)) for j in R for q in (0,1)]; two={frozenset(((x[0],x[1]),(x[2],x[3]))) for x in imp}
    for i_,(a,pa,va) in enumerate(L_):
        for k_,(b,pb,vb) in enumerate(L_[i_+1:],i_+1):
            if a==b or frozenset(((a,pa),(b,pb))) in two: continue
            for c,pc,vc in L_[k_+1:]:
                if c not in (a,b) and va&vb&vc==0 and frozenset(((a,pa),(c,pc))) not in two and frozenset(((b,pb),(c,pc))) not in two: wide.append(((a,pa),(b,pb),(c,pc)))
print("summary-flag relations",len(wide)-n0_)
print("control registers",len(ctl),[sym.get(f"l{j}","?")[:40] for j in ctl][:100],"state bits",len(STB),"state-dependent relations",len(tri),flush=True)
R0=list(R)

ny=lambda j: sym.get(f"l{j}",f"r{j}").replace("u_","")[:60]
def cex(prove,cs=None):
    step(const,eqs,imp,[prove]); b=f"{td}/h_{os.getpid()}.aig"
    subprocess.run(["yosys-abc","-c",f"read_aiger {b}; pdr; write_cex -n {td}/cx.txt"],capture_output=True,text=True)
    x=[int(l.split("=")[1]) for l in open(f"{td}/cx.txt").read().split("\n") if "@0=" in l]
    va=[0]*(mx+1); it=iter(x); cs=set(const); eq=dict(eqs)
    for k in I: va[k>>1]=next(it)
    for j,(q,_) in enumerate(Q):
        if j not in cs and j not in eq and j not in DEF: va[q>>1]=next(it)
    for g,(r_,f_,_p,b2) in DEF.items(): va[Q[g][0]>>1]=va[Q[b2 if va[Q[f_][0]>>1] else r_][0]>>1]
    for j,(q,_) in enumerate(Q):
        if j in eq: va[q>>1]=va[Q[eq[j]][0]>>1]
    for o_,a,b_ in order: va[o_>>1]=(va[a>>1]^(a&1))&(va[b_>>1]^(b_&1))
    return va

def show(prove):
    va=cex(prove); f=lambda l: va[l>>1]^(l&1); hide="rdat|PORT|cpuregs|reg_pc|next_pc|reg_out|imm|rdata|reg_op|rom|dbg_mem_w"
    print("   CEX",prove[0],[(ny(z),f(Q[z][1])) for z in (prove[1] if isinstance(prove[1],tuple) else (prove[1],)) if isinstance(z,int)]); print("     now 1:",[ny(j) for j in range(nl) if f(Q[j][0]) and not re.search(hide,ny(j)) and (SIDE.get(j)=="gold" or j in lone)],flush=True)
for rnd in range(200):
    todo=[("const",j) for j in const]+[("eq",e) for e in eqs]+[("imp",i) for i in imp]+[("def",g) for g in DEF]+[("tri",x) for x in tri]+[("wide",x) for x in wide]
    bad=step(const,eqs,imp,todo); k=collections.Counter(a for a,_ in bad); print("round",rnd,dict(k),round(time.time()-t0),"s",flush=True)
    if not bad: break
    if rnd==0 or os.environ.get("ALLR"):
        nm=lambda j: sym.get(f"l{j}",f"r{j}")
        print("   const:",[nm(j) for a,j in bad if a=="const"][:20]); print("   eq:",collections.Counter((re.sub(r"\[\d+\]|\d+","#",nm(j[0])),re.sub(r"\[\d+\]|\d+","#",nm(j[1]))) for a,j in bad if a=="eq").most_common(14))
    ny=lambda j: sym.get(f"l{j}",f"r{j}").replace("u_","")[:44]
    print("    eq:",[(ny(x[0]),ny(x[1])) for a_,x in bad if a_=="eq"][:6]," const:",[ny(x) for a_,x in bad if a_=="const"][:6],flush=True)
    done_=set()
    for a_,x in bad:
        q_=re.sub(r"\[.*","",ny(x[0]) if a_=="eq" else a_)
        if a_ in("eq","def","const","wide") and q_ not in done_ and len(done_)<4: done_.add(q_); show((a_,x))
    for a_,x in bad:
        if a_=="def": del DEF[x]
    B=set(bad); tri=[x for x in tri if ("tri",x) not in B]
    cset=set(ctl)
    for a_,x in bad:
        if a_=="imp" and x[0] in cset and x[2] in cset:
            for s_ in STT:
                if not {q_[0] for q_ in s_}&{x[0],x[2]}: tri.append((s_,)+tuple(x))
    wide=[x for x in wide if ("wide",x) not in B]; groups=collections.defaultdict(list)
    for a,x in bad:
        if a=="const": groups["0"].append(x)
        elif a=="eq": groups[x[1]].append(x[0])
    const=[x for x in const if ("const",x) not in B]; eqs=[e for e in eqs if ("eq",e) not in B]; imp=[x for x in imp if ("imp",x) not in B]
    old=sorted({x for z in imp for x in (z[0],z[2])}|set(R0)); fresh=[]
    for g in groups.values():
        g.sort(key=lambda x: (f"l{x}" not in sym,x)); fresh.append(g[0]); eqs+=[(x,g[0]) for x in g[1:]]
    for f0 in fresh:
        for y in old:
            if y!=f0: imp+=rel(f0,y)
        old.append(f0)
    R0=old
f=step(const,eqs,imp,[("out",i) for i in range(no)])
print("INDUCTIVE:",len(const),"constants",len(eqs),"equalities",len(imp),"implications",len(tri),"state relations",len(wide),"wide; outputs that can differ:",len(f),[sym.get(f"o{i}") for _,i in f][:10],round(time.time()-t0),"s")

json.dump({"_about":"relations between the registers of the miter; registers by index in the aag's latch list; a literal is [register, inverted]",
  "never":[[[j,0]] for j in const]+[[[a,p],[b,q]] for a,p,b,q in imp]+[[list(x) for x in s_]+[[a,p],[b,q]] for s_,a,p,b,q in tri]+[[list(x) for x in w] for w in wide],
  "equal":[list(e) for e in eqs],"mux":[[g,h[3],h[1],h[0]] for g,h in DEF.items()]},open(td+"/rel.json","w"))
