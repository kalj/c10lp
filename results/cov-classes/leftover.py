import os,sys
exec(open("results/cov-classes/classread.py").read().split('if __name__=="__main__":')[0])
WF,WL=int(os.environ.get("WF","150")),int(os.environ.get("WL","120"))
def common(k,code):
    """offsets set and unexplained in every use; number of uses, designs"""
    us=uses[k]; by=collections.defaultdict(list)
    for x in us: by[x[1]].append(x)
    for x in by.values(): random.Random(1).shuffle(x)
    pick=[]; i=0
    while len(pick)<min(NMAX,len(us)):
        for x in by.values():
            if i<len(x) and len(pick)<NMAX: pick.append(x[i])
        i+=1
    I=None; n=0; des=set()
    for b,(u,v) in pick:
        hs=ix["hops"][b]
        if sum(h[1]==v for h in hs)!=1: continue
        p0=CS.parse(v); f0,l0=CS.vanchor(*p0[1:3],anc); claim=set()
        for h in hs:
            if h==(u,v): continue
            p=CS.parse(h[1])
            if abs(p[1]-p0[1])>12 or abs(p[2]-p0[2])>8: continue
            claim|=cells(*h) or set()
        a=ix["cells"][b]; a=a[(a>=(f0-WF)*ROW)&(a<(f0+WF+1)*ROW)]; l=a%ROW; a=a[(l>=l0-WL)&(l<=l0+WL)].tolist()
        rel={(z//ROW-f0,z%ROW-l0) for z in a if z not in claim}-set(code); n+=1; des.add(b)
        I=rel if I is None else I&rel
    return I or set(),n,len(des)
def job2(k):
    h=tk[k][0]; o,code=truth[h]; I,n,d=common(k,code); out=[("right" if o else "WRONG",None,len(I),n,d)]
    if o and len(code)>1:
        for c in sorted(code):
            I2,_,_=common(k,code-{c}); r=None; old=truth[h]; truth[h]=(o,frozenset(code-{c})); z=one(k); truth[h]=old
            acc=not(z[1].get("missing") or z[1].get("extra")) and z[1].get("equal",0)+z[1].get("equal, unpriced near",0)>0
            out.append(("missing","reader accepts" if acc else "reader rejects",len(I2),n,d))
    return out
if __name__=="__main__":
    with Pool(8) as P: Z=[x for y in P.map(job2,[k for k in uses if k in tk],chunksize=8) for x in y]
    T=collections.Counter((a,str(b),"left-over" if c else "clean","builds "+("1" if d<2 else "2-3" if d<4 else "4-7" if d<8 else "8-15" if d<16 else "16+")) for a,b,c,n,d in Z)
    for x in sorted(T): print(x,T[x])
