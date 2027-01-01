import sys,os,subprocess,tempfile,re,json
sys.path[:0]=["lib","flow"]
import srcrom,eqproof
src,top=sys.argv[1],sys.argv[2]; T=os.environ["CLAUDE_JOB_DIR"]+"/tmp/"
models=("read_verilog -overwrite +/intel/cyclone10lp/cells_sim.v; read_verilog -overwrite data/dffeas_equiv.v; read_verilog -overwrite yosys/c10lp_alu_sim.v; read_verilog -overwrite yosys/c10lp_m9kramw_sim.v; ")
td=T+"srcdbg"; os.makedirs(td,exist_ok=True)
for n,(load,last) in enumerate(srcrom.loads(models,src,top,f"out/{top}.json",td,300,early=True)):
    open(f"{td}/load{n}.txt","w").write(load); print(n,last,load[:300])
    break
