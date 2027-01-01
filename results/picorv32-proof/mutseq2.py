import json,os,sys,random,subprocess,re
T=os.environ["CLAUDE_JOB_DIR"]+"/tmp/"; seed=int(sys.argv[1]); rnd=random.Random(seed); D=f"{T}mut{seed}"; os.makedirs(D,exist_ok=True)
d=json.load(open(T+"dcw/sec.json")); g=d["modules"]["gate"]["cells"]
for c in g.values():
    if c["type"]=="$adff":
        assert c["connections"]["ARST"]==["1"] and int(c["parameters"]["ARST_POLARITY"],2)==0
        c["type"]="$dff"; del c["connections"]["ARST"],c["port_directions"]["ARST"],c["parameters"]["ARST_POLARITY"],c["parameters"]["ARST_VALUE"]
L=[n for n,c in g.items() if c["type"]=="$shiftx" and all(b in("0","1") for b in c["connections"]["A"])]
what="none"
if seed:
    n=rnd.choice(sorted(L)); A=g[n]["connections"]["A"]; i=rnd.randrange(len(A)); A[i]="10"[int(A[i])]; what=f"{n[:70]} bit {i} of {len(A)}"
print("LUTs",len(L),"mutation:",what,flush=True)
json.dump(d,open(D+"/secn.json","w"))
r=subprocess.run(["yosys","-q","-p",f"read_json {D}/secn.json; hierarchy -check -top top; flatten; async2sync; techmap; opt_clean; dfflegalize -cell $_DFF_P_ 0; techmap; opt_clean; abc -g AND; techmap; opt_clean; setundef -init -zero; write_aiger -zinit -ascii -symbols {D}/secn.aag"],capture_output=True,text=True)
if r.returncode: print(r.stderr[-500:]); raise SystemExit(1)
def body(f):
    L=open(f).read().split("\n"); return L[:1+sum(map(int,L[0].split()[2:6]))]
if seed and body(D+"/secn.aag")==body(T+"mut0/secn.aag"): print("NO EFFECT: same circuit"); raise SystemExit(3)
p=subprocess.run([sys.executable,T+"seqeq_m.py",D,"400"],capture_output=True,text=True); o=p.stdout
print("\n".join(l[:200] for l in o.split("\n") if re.match("simulated|always|round|INDUC|bypass|DEF",l.strip())),p.stderr[-300:])
