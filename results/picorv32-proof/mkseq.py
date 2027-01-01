import os
T=os.environ["CLAUDE_JOB_DIR"]+"/tmp/"; s=open(T+"houdini2.py").read()
def rep(a,b):
    global s
    assert s.count(a)==1,(s.count(a),a[:80]); s=s.replace(a,b)
a=s.index("r=subprocess.run("); b=s.index('L=open(f"{td}/sec.aag")'); s=s[:a]+s[b:]
rep('L=open(f"{td}/sec.aag")','L=open(f"{td}/secn.aag")')
a=s.index("sym=dict("); b=s.index("\n",a)
s=s[:a]+'''sym={}; AL=collections.defaultdict(dict)
for l in L[p:]:
    m_=re.match(r"([ilo])(\\d+) (.*)",l)
    if m_:
        z=m_[3].split(); sym[m_[1]+m_[2]]=min(z,key=lambda q:("$" in q,len(q)))
        if m_[1]=="l":
            for q in z:
                w=re.fullmatch(r"u_(gold|gate)\\.(.*)",q)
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
RD=[(AL["gold"][f"rdat[{i}]"],AL["gate"][f"rdat[{i}]"]) for i in range(32)]
INS=next(AL["gold"][q] for q in ("instr","cpu.mem_instr","cpu.dbg_mem_instr") if q in AL["gold"])
REAL=int(os.environ.get("REAL","0"))'''+s[b:]
rep("S=[lit(n) for _,n in Q]",'''N_=[lit(n) for _,n in Q]
    if c>=REAL:                                         # from here on any program with this netlist's shared bits, in place of the built-in one
        ins=S[INS]
        for (g_,t_),w_ in zip(RD,words()): N_[g_]=N_[t_]=(w_&ins)|(N_[g_]&~ins&FULL)
    S=N_''')
# mux forms found here
rep('DEF={int(g):h[0] for g,h in json.load(open(f"{td}/muxforms.json")).items()}','''_sz=collections.Counter(cls[sig[j]] for j in range(nl) if sig[j])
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
print("bypass forms for",len(DEF),"of",len(gq),flush=True)''')
a=s.index('    if k["def"]:'); b=s.index("\n",a)
s=s[:a]+'''    ny=lambda j: sym.get(f"l{j}",f"r{j}").replace("u_","")[:44]
    print("    eq:",[(ny(x[0]),ny(x[1])) for a_,x in bad if a_=="eq"][:6]," const:",[ny(x) for a_,x in bad if a_=="const"][:6],flush=True)
    for a_,x in bad:
        if a_=="def": print("    DEF lost",ny(x)); raise SystemExit'''+s[b:]
open(T+"seqeq.py","w").write(s)
s=open(T+"seqeq.py").read()
rep("    C=(vio[0]^1) if vio else 1",'''    C=(vio[0]^1) if vio else 1''')
rep("    vio=[AND(now(a,sa),now(b,sb)) for a,sa,b,sb in imp]","    vio=[AND(now(a,sa),now(b,sb)) for a,sa,b,sb in imp]+[AND(now(s_,0),AND(now(a,sa),now(b,sb))) for s_,a,sa,b,sb in tri]")
rep('        elif kind=="imp": z=','        elif kind=="tri": z=AND(nxt(it[0],0),AND(nxt(it[1],it[2]),nxt(it[3],it[4])))\n        elif kind=="imp": z=')
rep('+[("def",g) for g in DEF]\n','+[("def",g) for g in DEF]+[("tri",x) for x in tri]\n')
rep("    B=set(bad); groups",'    B=set(bad); tri=[x for x in tri if ("tri",x) not in B]; groups')
rep("R0=list(R)",'''ctl=[j for j in R if sig[j] and not re.search(r"reg_op|pcpi_rs|pc\\[|rdata|cpuregs|imm|reg_out|alu_out|RD_DATA|rdat\\[|rom\\[|adr\\[|addr|p[01]\\[|wdata|next_pc|dbg_mem_w|ram\\d",sym.get(f"l{j}",""))]
STB=[j for j in R if re.search(r"cpu_state",sym.get(f"l{j}",""))]
pairs=set(imp); tri=[]
for s_ in STB:
    ss=sig[s_]; z=[j for j in ctl if j not in STB]
    lit_=[(j,p,sig[j]^(ALL if p else 0)) for j in z for p in (0,1)]
    lit_=[(j,p,v&ss) for j,p,v in lit_ if v&ss]
    for i_,(a,pa,va) in enumerate(lit_):
        for b,pb,vb in lit_[i_+1:]:
            if a!=b and va&vb==0 and (a,pa,b,pb) not in pairs and (b,pb,a,pa) not in pairs: tri.append((s_,a,pa,b,pb))
print("control registers",len(ctl),[sym.get(f"l{j}","?")[:40] for j in ctl][:100],"state bits",len(STB),"state-dependent relations",len(tri),flush=True)
R0=list(R)''')
s=s.replace('"implications; outputs','"implications",len(tri),"state relations; outputs')
open(T+"seqeq.py","w").write(s)
s=open(T+"seqeq.py").read()
rep('ctl=[j for j in R if sig[j] and not','ctl=[j for j in R if sig[j] and (j in lone and not re.search("cpuregs|RD_DATA",sym.get(f"l{j}",""))) or sig[j] and not')
rep('re.search(r"cpu_state",','re.search(r"cpu_state|latched_stalu|latched_store|latched_branch|mem_do_|decoder_trigger|mem_state",')
open(T+"seqeq.py","w").write(s)
s=open(T+"seqeq.py").read()
rep("    while len(vio)>1:",'''    def ALLOF(x):
        o=1
        for j,q in x: o=AND(o,now(j,q))
        return o
    vio+=[ALLOF(x) for x in wide]
    while len(vio)>1:''')
rep('        elif kind=="imp": z=','''        elif kind=="wide":
            z=1
            for j,q in it: z=AND(z,nxt(j,q))
        elif kind=="imp": z=''')
rep('+[("tri",x) for x in tri]\n','+[("tri",x) for x in tri]+[("wide",x) for x in wide]\n')
rep('tri=[x for x in tri if ("tri",x) not in B]; groups','tri=[x for x in tri if ("tri",x) not in B]; wide=[x for x in wide if ("wide",x) not in B]; groups')
rep('print("control registers"','''cs_=[j for j in R if re.search(r"cpu_state\\[",sym.get(f"l{j}","")) and sig[j]]; RST=next(j for j in R if re.search(r"\\.rc\\[4\\]$",sym.get(f"l{j}","")))
wide=[((RST,0),)+tuple((j,1) for j in cs_)]; t_=sig[RST]
for j in cs_: t_&=ALL^sig[j]
print("one state bit is always set after reset:",t_==0,len(cs_)); wide=wide if t_==0 else []
print("control registers"''')
rep('len(tri),"state relations; outputs','len(tri),"state relations",len(wide),"wide; outputs')
open(T+"seqeq.py","w").write(s)
s=open(T+"seqeq.py").read()
c=open(T+"seqcex.py").read(); a=c.index("\nny=lambda j"); b=c.index("for e in eqs:\n    if any(z in ny")
rep("for rnd in range(200):",c[a:b]+'''
def show(prove):
    va=cex(prove); f=lambda l: va[l>>1]^(l&1); hide="rdat|PORT|cpuregs|reg_pc|next_pc|reg_out|imm|rdata|reg_op|rom|dbg_mem_w"
    print("   CEX",prove[0],[(ny(z),f(Q[z][1])) for z in (prove[1] if isinstance(prove[1],tuple) else (prove[1],)) if isinstance(z,int)]); print("     now 1:",[ny(j) for j in range(nl) if f(Q[j][0]) and not re.search(hide,ny(j)) and (SIDE.get(j)=="gold" or j in lone)],flush=True)
for rnd in range(200):''')
rep('    for a_,x in bad:\n        if a_=="def"','''    done_=set()
    for a_,x in bad:
        q_=re.sub(r"\\[.*","",ny(x[0]) if a_=="eq" else a_)
        if a_ in("eq","def","const","wide") and q_ not in done_ and len(done_)<4: done_.add(q_); show((a_,x))
    for a_,x in bad:
        if a_=="def"''')
open(T+"seqeq.py","w").write(s)
s=open(T+"seqeq.py").read()
rep('tri=[x for x in tri if ("tri",x) not in B]; wide','''tri=[x for x in tri if ("tri",x) not in B]
    cset=set(ctl); live={Q_ for Q_ in STB}
    for a_,x in bad:
        if a_=="imp" and x[0] in cset and x[2] in cset:
            for s_ in STB:
                if s_ not in (x[0],x[2]): tri.append((s_,)+tuple(x))
    wide''')
open(T+"seqeq.py","w").write(s)
s=open(T+"seqeq.py").read()
# a state is a tuple of literals
rep("[AND(now(s_,0),AND(now(a,sa),now(b,sb))) for s_,a,sa,b,sb in tri]","[AND(SN(s_),AND(now(a,sa),now(b,sb))) for s_,a,sa,b,sb in tri]")
rep("    vio=[AND(now(a,sa)",'''    def CJ(f,t):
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
    vio=[AND(now(a,sa)''')
rep('z=AND(nxt(it[0],0),AND(nxt(it[1],it[2]),nxt(it[3],it[4])))','z=AND(SX(it[0]),AND(nxt(it[1],it[2]),nxt(it[3],it[4])))')
rep("pairs=set(imp); tri=[]",'''STB=[j for j in STB if sig[j]]
by_=lambda q: [j for j in R if re.search(q,sym.get(f"l{j}",""))]
TRG=by_(r"\\.decoder_trigger$"); PSE=by_(r"\\.decoder_pseudo_trigger$"); print("trigger registers",len(TRG),len(PSE))
STT=[((j,0),) for j in STB+PSE]+[((j,0),(t,1)) for t in TRG for j in STB+PSE if j!=t]
def ssig(t):
    o=ALL
    for j,q in t: o&=sig[j]^(ALL if q else 0)
    return o
STT=[t for t in STT if ssig(t)]
pairs=set(imp); tri=[]''')
rep("for s_ in STB:\n    ss=sig[s_]; z=[j for j in ctl if j not in STB]","for s_ in STT:\n    ss=ssig(s_); z=[j for j in ctl if j not in [q_[0] for q_ in s_]]")
rep('''            for s_ in STB:
                if s_ not in (x[0],x[2]): tri''','''            for s_ in STT:
                if not {q_[0] for q_ in s_}&{x[0],x[2]}: tri''')
rep("    cset=set(ctl); live={Q_ for Q_ in STB}\n","    cset=set(ctl)\n")
open(T+"seqeq.py","w").write(s)
s=open(T+"seqeq.py").read()
rep('print("control registers"','''n0_=len(wide); fl=[j for j in ctl if re.search(r"instr_|is_|latched|mem_do|trigger",sym.get(f"l{j}",""))]
for t in STT:
    ss=ssig(t)
    for P in fl:
        pv=sig[P]&ss
        if not pv or pv==ss: continue
        g=[j for j in fl if j!=P and sig[j]&ss and sig[j]&ss&(ALL^sig[P])==0]; o=0
        for j in g: o|=sig[j]
        if 2<=len(g)<=24 and pv&(ALL^o)==0: wide.append(t+((P,0),)+tuple((j,1) for j in g))
print("summary-flag relations",len(wide)-n0_)
print("control registers"''')
open(T+"seqeq.py","w").write(s)
