import sys,json,gzip,os,collections
sys.path[:0]=["lib","flow","mapping"]; import valexist as V
T=os.environ["CLAUDE_JOB_DIR"]+"/tmp/"; op=lambda f: json.load(gzip.open(f) if f.endswith("gz") else open(f))
ent=set(op("out/entry56_codes.json"))-{"_about"}; pr=set(op("docs/goal_d/probed_own.json.gz")["confirmed"]); need=ent-pr; print("entry",len(ent),"without a probe",len(need))
who=collections.defaultdict(list); n=collections.Counter()
for f in V.records():
    d=op(f)
    if not isinstance(d,dict): continue
    for k,e in d.items():
        if not isinstance(e,dict) or str(e.get("certified"))!="True" or str(e.get("identical"))!="True": continue
        s=e.get("switches"); hs=list(s) if isinstance(s,dict) else [h if isinstance(h,str) else h[0] for h in s] if isinstance(s,list) else None
        if hs is None: continue
        hs=V.leads_on([h for h in hs if isinstance(h,str) and h.count("->")==1])
        if e.get("routed switches"): hs&=set(e["routed switches"])
        for h in hs&need:
            n[h]+=1
            if len(who[h])<3: who[h].append(f"{os.path.basename(f)}:{k}")
print("named",len(who),"missing",sorted(need-set(who))[:5],"| designs per switch: 1:",sum(v==1 for v in n.values()),"2-4:",sum(2<=v<5 for v in n.values()),"5+:",sum(v>=5 for v in n.values()),"| records",len({x.split(":")[0] for v in who.values() for x in v}))
with gzip.GzipFile(T+"results-wt/results/own56/identical1192.json.gz","wb",mtime=0) as g: g.write(json.dumps({h:{"designs":n[h],"e.g.":who[h]} for h in sorted(who)}).encode())
L=[set(l) for l in (op(f) for f in sorted(__import__("glob").glob(T+"results-wt/results/own56/run/chunk??.json")))]; con=op(T+"own56all.json"); a=set().union(*L); print("chunk lists",len(a),"sum",sum(map(len,L)),"no record:",sorted(a-set(con)),"; not measured:",[(h,con[h]["verdict"],con[h]["honoured"]) for h in a if h in con and con[h]["verdict"]=="not measured"])
