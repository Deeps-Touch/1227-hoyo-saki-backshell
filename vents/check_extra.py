"""Check one ring independently at arrival. No changes to frozen geometry or calibration."""
from complete import *
def run(pose,g,output):
 work=HERE/'ring_checks'/output
 work.mkdir(exist_ok=True,parents=True);bind(work)
 with open(work/'solve.log','w',encoding='utf8') as f,redirect_stdout(f):
  C,T=solve_group(work,read(pose),g)
  T['basis']=str(pose)
  dump(work/'cameras.json',C);dump(work/'transform.json',T)
 print(g,len(C),T['metrics'],flush=True)
if __name__=='__main__':run(*sys.argv[1:])
