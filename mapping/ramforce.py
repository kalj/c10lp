#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#106, RAM: which lines of a block its 28 inputs can use with the switches that passed (are they enough for all pins at once?), and which
switches to force in builds for the missing ones -> mapping/ram_force.json.   ramforce.py CANDIDATES.json.gz STRICT_SWITCHES.json"""
import collections
import glob
import gzip
import json
import re
import sys

C=json.load(gzip.open(sys.argv[1],"rt")); print({k:(len(v) if hasattr(v,"__len__") else v) for k,v in C.items()} if len(C)<20 else len(C))
E=C.get("candidates") or C.get("hops") or C.get("entries") or C
v=collections.Counter(x.get("verdict") for x in E.values() if isinstance(x,dict)); print(v)
k=next(h for h,x in E.items() if isinstance(x,dict) and x.get("verdict")=="in"); print(k,json.dumps(E[k])[:900])
IN={h for h,x in E.items() if isinstance(x,dict) and x.get("verdict")=="in"}
rel={h for h in json.load(open("out/entry106_codes.json")) if not h.startswith("_")}
t=json.load(open("out/m9kram_ports.json"))["ports"]
S=json.load(open(sys.argv[2])); S=S if isinstance(S,list) else S.get("switches",S); fed={h.split("->")[1] for h in S if "->" in h and h not in rel}
def lines(site,pool):
    L=collections.defaultdict(list)
    for h in pool:
        u,w=h.split("->"); m=re.match(r"LOCAL_INTERCONNECT_"+site+r"_N0_I(\d+)$",w)
        if m and u in fed: L[int(m[1])].append(u)
    return L
def short(L):
    own={}
    def go(p,seen):
        for l in map(int,t[p]):
            if l in L and l not in seen:
                seen.add(l)
                if l not in own or go(own[l],seen): own[l]=p; return True
        return False
    return [p for p in sorted(t,key=lambda p:len([1 for l in t[p] if int(l) in L])) if not go(p,set())]
for y in (9,10,11):
    s=f"X13_Y{y}"; L=lines(s,IN|rel); print(s,"lines",len(L),"short",short(L),{p:sum(int(l) in L for l in t[p]) for p in t if sum(int(l) in L for l in t[p])<8})
print("=====")
G={}
for p in t: G.setdefault(tuple(sorted(map(int,t[p]))),[]).append(p)
low=[(set(g),ps) for g,ps in G.items()]
sets={"WE group":set(map(int,t["WE"])),"A0 group":set(map(int,t["A0"]))}
for n,x in sets.items(): print(n,len(x),sorted(x),"pins with these lines:",[p for p in t if len(set(map(int,t[p]))&x)>=15])
print("overlap",sorted(sets["WE group"]&sets["A0 group"]))
use=collections.defaultdict(lambda:collections.defaultdict(lambda:collections.defaultdict(lambda:[0,0])))
for f in glob.glob("out/builds/*ramp-*rcfroutes.json"):
    m=re.search(r"ramp-(\w+?)-X(\d+)_Y(\d+)-s(\d+)__",f)
    if m[1]=="rom": continue
    x,y,sd=int(m[2]),int(m[3]),int(m[4]); s=set()
    for br in json.load(open(f))["nets"].values():
        for b in br:
            for a,c in zip(b["path"],b["path"][1:]):
                if c.startswith(f"LOCAL_INTERCONNECT_X{x}_Y{y}_"): s.add((a,int(c.rsplit("_I",1)[1])))
    for a,l in s:
        q=re.match(r"(R4|C4)_X(\d+)_Y(\d+)_N0_I(\d+)$",a)
        if q: use[x][(q[1],int(q[2])-x,int(q[3])-y,int(q[4]),l)][y][sd%2]+=1
name=lambda x,y,r:f"{r[0]}_X{x+r[1]}_Y{y+r[2]}_N0_I{r[3]}"
force=[]
for x in (13,25):
    for gn,g in sets.items():
        have={l for l in g if all(l in lines(f"X{x}_Y{y}",IN|rel) for y in (9,10,11))}
        want=(10 if gn=="WE group" else 8)
        cand=collections.defaultdict(list)
        for r,ys in use[x].items():
            if r[4] in g and all(name(x,y,r) in fed for y in (9,10,11)):
                cand[r[4]].append((sum(sum(v) for v in ys.values()),len(ys),r))
        rank=sorted((l for l in cand if l not in have),key=lambda l:-sum(c[0] for c in sorted(cand[l],reverse=True)[:2]))
        extra=rank[:max(0,want-len(have)+2)]
        print(f"X{x} {gn}: lines usable at all three rows now {len(have)}; force into",extra)
        for l in extra:
            for n_,k,r in sorted(cand[l],key=lambda c:c[:2],reverse=True)[:2]: force.append(dict(column=x,group=gn,line=l,source=[r[0],r[1],r[2],r[3]],uses=n_,rows_seen=k))
print(len(force),"relative switches"); print(collections.Counter((f["column"],f["group"]) for f in force)); print(sorted(f["uses"] for f in force))
json.dump({"_about":"#106 RAM, step B: switches to force into the block's lines at X13 / X25, rows Y9, Y10, Y11 (each at all three rows). source: [wire kind, column offset, row offset, index] from the block's position; group: which pins can use the line","force":force},open("mapping/ram_force.json","w"),indent=0)
