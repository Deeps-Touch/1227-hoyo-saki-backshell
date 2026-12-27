"""Keep unflipped camera bundle and aligned object cameras as separate deliverables."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
from dual import solve
from tables import *
def join(source,root,config):
 D=Path(root);D.mkdir(parents=True,exist_ok=True)
 mapping=json.loads(Path(config).read_text(encoding='utf-8-sig'))
 Z=json.load(open(Path(source)/'cameras.json'))
 grouped=sorted(set(k[:3] for k in Z))
 transforms={}
 for g in grouped:
  if int(g)<221:continue
  path=mapping[g]
  use=json.load(open(path))
  if g=='221' or any(v['n']==0 for k,v in Z.items() if k.startswith(g+'/')):
   p=D/('refit'+g)
   solve(source,p,[g],path)
   Z.update({k:v for k,v in json.load(open(p/'cameras.json')).items() if k.startswith(g+'/')})
  transforms[g]=dict(R=use['R'],t=use['t'],from_file=path,convention='object A = R @ object B + t; mm; column vectors')
 dst=D/'disk';dst.mkdir(exist_ok=True);(dst/'cameras.json').write_text(json.dumps(Z))
 table(source,dst,D/'tables')
 Z=json.load(open(D/'tables/cameras.json'))
 aligned={}
 for k,v in Z.items():
  g=k[:3]
  assert v['n'] or v.get('rings',0)>=4 or v.get('vents',0)>=8,k
  if g in transforms:
   row=transforms[g];U=np.array(row['R']);T=np.array(row['t'])
   assert abs(np.linalg.det(U)-1)<1e-5
   R=np.asarray(v['R'])@U.T;t=np.array(v['t'])-R@T
   v=dict(v,R=R.tolist(),t=t.tolist())
  aligned[k]=v
 audit=json.loads((D/'tables/fit.json').read_text())
 for r in audit['groups']:
  if r['step_min']<4.6 or r['step_max']>9.1: print('IMPORTANT irregular step',r['group'],r['step_min'],r['step_max'])
 (D/'transforms.json').write_text(json.dumps(transforms,indent=1))
 (D/'cameras.json').write_text(json.dumps(aligned))
if __name__=='__main__':join(*sys.argv[1:])
