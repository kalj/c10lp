import json,copy,sys; sys.path.insert(0,"."); import jointcheck as J
R=json.load(open("jc/rel.json")); M="jc/secn.aag"
print("real:",J.check(M,R))
for s in (101,106,107,112,113,114,118,119,120,121,122,124,125,127,128,129):
    try: r=J.check(f"mut{s}/secn.aag",R)
    except SystemExit as e: r=(False,str(e))
    print(s,"PROVED" if r[0] else "refused",r[1][-60:] if not r[0] else "",flush=True)
def ed(f): r=copy.deepcopy(R); f(r); return r
n=len(R["never"]); big=[i for i,t in enumerate(R["never"]) if len(t)>3]
for name,f in (("no mux",lambda r:r.update(mux=[])),("no equal",lambda r:r.update(equal=[])),("one equal gone",lambda r:r["equal"].pop(200)),("no wide",lambda r:r.update(never=[t for t in r["never"] if len(t)<4])),
  ("no state relations",lambda r:r.update(never=[t for t in r["never"] if len(t)!=3])),("no constants",lambda r:r.update(never=[t for t in r["never"] if len(t)!=1])),
  ("false: register 500 never 1",lambda r:r["never"].append([[500,0]])),("false: two registers equal",lambda r:r["equal"].append([R["mux"][0][0],R["mux"][1][0]])),("mux swapped",lambda r:r["mux"].__setitem__(0,[R["mux"][0][0],R["mux"][0][3],R["mux"][0][2],R["mux"][0][1]]))):
    r=J.check(M,ed(f)); print(name,"->","PROVED" if r[0] else "refused",r[1][-50:],flush=True)
