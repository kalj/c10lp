# SPDX-License-Identifier: GPL-3.0-or-later
"""step 3: judge.py SCAN.pkl [MIN] : for every released u->v and every cell of the mux, the rate under each driver seen.
own: rate 1 for u's cells (missing/extra?), others: intermediate rates; companions = a cell of u's code never separated"""
import pickle,sys,collections,json
S=pickle.load(open(sys.argv[1],"rb")); D=pickle.load(open("codes.pkl","rb")); MIN=int(sys.argv[2]) if len(sys.argv)>2 else 10
cells,H=S["cells"],S["hops"]; by=collections.defaultdict(dict)
for (w,v),e in H.items():
    if w!="*two": by[v][w]=e
own=collections.Counter(); ex=collections.defaultdict(list); mid=collections.Counter(); T=collections.Counter()
for v,d in D.items():
    for u,(cs,t) in d.items():
        t=t.split(" (corpus, eq")[0]; T[t]+=1; e=by[v].get(u)
        if e:                                            # u's own uses: its cells set, the mux's other cells clear
            miss=[c for i,c in enumerate(cells[v]) if c in cs and e[i+1]<e[0]]; add=[c for i,c in enumerate(cells[v]) if c not in cs and e[i+1]>0]
            own[(t,"used >= MIN" if e[0]>=MIN else "used less","a code cell not always set" if miss else "another mux cell set" if add else "as coded")]+=1
            if (miss or add) and len(ex[(t,"own")])<9: ex[(t,"own")].append((u,v,cs,e,cells[v]))
        else: own[(t,"never used here","")]+=1
        r=[]
        for i,c in enumerate(cells[v]):
            if c not in cs: continue
            o=[(w,x) for w,x in by[v].items() if w!=u and x[0]>=MIN]
            if not o: r.append("no other driver"); continue
            bad=[(w,x[0],x[i+1]) for w,x in o if 0.02*x[0]<x[i+1]<0.98*x[0]]
            r.append("mixed" if bad else "0 or 1")
            if bad and len(ex[(t,"mixed")])<9: ex[(t,"mixed")].append((u,v,c,bad[:4]))
        mid[(t,"mixed" if "mixed" in r else "no other driver" if "no other driver" in r else "0 or 1")]+=1
print("builds",S["builds"]); [print(" ",k,x) for k,x in sorted(own.items())]; print("rate of each code cell under the wire's other drivers:"); [print(" ",k,x) for k,x in sorted(mid.items())]
for k,l in ex.items(): print("==",k); [print("   ",str(x)[:420]) for x in l]
