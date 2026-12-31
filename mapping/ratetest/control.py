# SPDX-License-Identifier: GPL-3.0-or-later
"""controls: 400 released codes get one cell of the switch that most often follows them (a companion's cell), 400 get none; plus rd270156's code"""
import pickle,random,collections,os,subprocess
S=pickle.load(open("full.pkl","rb")); D=pickle.load(open("codes.pkl","rb")); H=S["hops"]; rnd=random.Random(7)
on=collections.defaultdict(list); by=collections.defaultdict(dict)
for (w,v),e in H.items():
    if w=="*two": continue
    by[v][w]=e[0]; on[w].append((e[0],v))
pool=[(u,v) for v,d in D.items() for u in d if by[v].get(u,0)>=3 and sum(n>=10 for w,n in by[v].items() if w!=u)>=1 and on.get(v)]
rnd.shuffle(pool); seen=set(); seed={}
for u,v in pool:
    if v in seen or len(seed)>=400: continue
    n,x=max(on[v]); ex=D.get(x,{}).get(v)
    if not ex: continue
    c=[q for q in ex[0] if q not in S["cells"][v]]
    if c: seed[(u,v)]=c[0]; seen.add(v)
cells={v:list(S["cells"][v])+[c] for (u,v),c in seed.items()}
B="C4_X17_Y0_N0_I27"; cells[B]=[(923,85,7),(930,125,7)]
pickle.dump(cells,open("cells_ctl.pkl","wb")); subprocess.run(["python3",os.path.join(os.path.dirname(os.path.abspath(__file__)),"scan.py"),"all","8","ctl.pkl"],env=dict(os.environ,RT_CELLS=os.getcwd()+"/cells_ctl.pkl"),check=True)
R=pickle.load(open("ctl.pkl","rb"))["hops"]; res=collections.Counter(); miss=[]
g=collections.defaultdict(dict)
for (w,v),e in R.items():
    if w!="*two": g[v][w]=e
for (u,v),c in seed.items():
    k=len(cells[v]); rates=[(w,e[0],e[k]) for w,e in g[v].items() if w!=u and e[0]>=10]
    mixed=any(.02*n<s<.98*n for _,n,s in rates); same={s==n for _,n,s in rates}; uo=g[v][u]
    z="mixed: caught" if mixed else "0 under all others" if all(s<=.02*n for _,n,s in rates) else "1 under all others" if all(s>=.98*n for _,n,s in rates) else "0 or 1 by driver"
    res[(z,"in all of its own uses" if uo[k]==uo[0] else "not in all its own uses: caught by sweep")]+=1
print(len(seed),"seeded"); [print("  ",k,n) for k,n in res.most_common()]
print("rd270156's wire:"); [print("  ",w,e[:3]) for w,e in sorted(g[B].items())]
