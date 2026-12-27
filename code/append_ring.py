"""Extend an existing metric turntable calibration, locking the physical tag constellation.
Run from repository root with source/ and aligned/tables from V1.
"""
import json,os,sys,shutil
from pathlib import Path
os.environ['OPENBLAS_NUM_THREADS']='1'
import cv2 as cv, numpy as np
from scipy.spatial.transform import Rotation as Rot
from scipy.optimize import least_squares
import tables
def load(f):return json.loads(Path(f).read_text(encoding='utf-8-sig'))
def dump(f,q):
 f=Path(f);f.parent.mkdir(exist_ok=True,parents=True);t=f.with_suffix('.tmp')
 t.write_text(json.dumps(q));os.replace(t,f)
def solve(g,C,tags):
 files=sorted(Path('source',g).glob('????.json'))
 rec=[load(f) for f in files]
 assert [int(f.stem) for f in files]==list(range(1,len(files)+1))
 assert len(rec)>4 and len({p['lens'] for p in rec})==1 and 48<=rec[0]['lens']<=53
 base=C['222/0001'];K=np.array(base['K']);K[0,0]=K[1,1]=K[0,0]*rec[0]['lens']/50.;d=np.array(base['dist'])
 R,t,X,uv,idx,ids=[],[],[],[],[],[]
 for i,row in enumerate(rec):
  a=[];b=[]
  for k,p in row['tags'].items():
   if k not in tags:continue
   a.extend(tags[k]);b.extend(p);ids.extend([k]*4)
  assert len(b)>=4,(g,i+1,'needs object constraints')
  a=np.array(a,dtype=float);b=np.array(b,dtype=float)
  ok,r,p=cv.solvePnP(a,b,K,d,flags=cv.SOLVEPNP_ITERATIVE)
  assert ok and p[2,0]>0
  R.append(cv.Rodrigues(r)[0]);t.append(p.ravel());X.extend(a);uv.extend(b);idx.extend([i]*len(a))
 R=np.array(R);X=np.array(X);uv=np.array(uv);idx=np.array(idx);ids=np.array(ids)
 rel=R.transpose(0,2,1)@R[0]
 th=np.unwrap(np.arctan2(rel[:,1,0],rel[:,0,0]))
 v0=np.r_[Rot.from_matrix(R[0]).as_rotvec(),np.median(t,axis=0),K[0,0],th[1:]]
 def pars(v):
  k=K.copy();k[0,0]=k[1,1]=v[6]
  a=np.r_[0.,v[7:]]
  return k,Rot.from_rotvec(v[:3]).as_matrix()@Rot.from_euler('z',-a).as_matrix(),v[3:6],np.degrees(a)
 def e(v):
  k,U,T,_=pars(v)
  Y=np.einsum('nij,nj->ni',U[idx],X)+T
  return cv.projectPoints(Y,np.zeros(3),np.zeros(3),k,d)[0][:,0]-uv
 def opt(x,m):
  return least_squares(lambda v:np.r_[e(v)[m].ravel(),(v[6]-K[0,0])/75],x,x_scale='jac',loss='soft_l1',f_scale=.70,max_nfev=35).x
 v=opt(v0,np.ones(len(X),bool));k,U,T,a=pars(v)
 E=np.linalg.norm(e(v),axis=1)
 # Fit without one physical tag ID and score its corners in all photos where visible.
 L=[]
 for tag in sorted(set(ids)):
  m=ids!=tag
  if np.bincount(idx[m],minlength=len(rec)).min()<8:continue
  w=opt(v,m);L.extend(np.linalg.norm(e(w)[~m],axis=1))
 err=np.percentile(E,[50,95]);q=np.percentile(L,[50,95]).tolist() if L else None
 print(g,len(rec),'f',round(k[0,0],3),'span',round(a[-1],3),'step',np.round([np.diff(a).min(),np.diff(a).max()],3),'med p95',err,'loo',q,flush=True)
 assert np.diff(a).min()>0 and np.diff(a).max()<16 and err[0]<1.5 and err[1]<4.5
 for i,f in enumerate(files):
  z=E[idx==i]
  C[g+'/'+f.stem]=dict(K=k.tolist(),dist=d.tolist(),R=U[i].tolist(),t=T.tolist(),angle=float(a[i]),n=len(z)//4,err=float(np.median(z)),method='tags')
 return dict(group=g,tag_loo_med_p95_px=q,tag_loo_points=len(L))
def main(dst,groups):
 p=Path(dst);base=Path('aligned/tables')
 C={k:v for k,v in load(base/'cameras.json').items() if int(k[:3])<223}
 tags=load(base/'tag_xyz.json')
 info=load(base/'fit.json');info['groups']=[r for r in info['groups'] if int(r['group'])<223]
 for g in groups:info['groups'].append(solve(g,C,tags))
 dump(p/'cameras.json',C);dump(p/'fit.json',info);dump(p/'tag_xyz.json',tags)
 tables.table(p,p,p/'tables')
if __name__=='__main__':main(sys.argv[1],sys.argv[2:])

