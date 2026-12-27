"""Control point refinement on 2D marker observations in a new orientation."""
from mergeframes import *
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation
def refine(groups,T0,cams=None):
 if cams is None:cams=get_calib()
 keys=sorted([k for k in cams if k[:3] in groups and (home/'obs'/(k+'.json')).exists()])
 views=[Camera(k,cams[k]) for k in keys]
 det=[[q for q in json.loads((home/'obs'/(k+'.json')).read_text())['rings'] if q['q']>7] for k in keys]
 uv=[np.array([q['p'] for q in qs]) for qs in det]
 records=[q for q in json.loads((home/'A_validated.json').read_text())['rings'] if q['side']=='outside' and q['high']>=5 and q['median_px']<1.8]
 X=np.array([q['center'] for q in records]);C0=np.array([0,0,210.]);N=unit(X-C0)
 R0=np.array(T0['R']);t0=np.array(T0['t']);cb=(C0-t0)@R0
 def transform(x):
  R=Rotation.from_rotvec(x[:3]*.01).as_matrix()@R0
  t=C0+x[3:6]-R@cb
  return R,t
 def associate(x,limit):
  R,t=transform(x)
  P=(X-t)@R
  out=[];obs=[]
  for i,(c,u) in enumerate(zip(views,uv)):
   if not len(u):continue
   d=cdist(c.project(P),u)
   sel=np.argmin(d,axis=1);cos=np.sum(unit(c.center@R.T+t-X)*N,axis=1)
   idx=np.flatnonzero((cos>.13)&(np.min(d,axis=1)<limit)&(np.argmin(d,axis=0)[sel]==np.arange(len(X))))
   if len(idx):
    out.extend([(i,b) for b in idx]);obs.extend(u[sel[idx]])
  return np.array(out,dtype=int),np.array(obs)
 x=np.zeros(6)
 for lim in [24,16,10,7,5.5,4.5]:
  ids,m=associate(x,lim)
  if len(ids)<15 or len(np.unique(ids[:,1]))<6:raise ValueError('weak control points')
  fac=np.array([views[i].f for i in ids[:,0]])
  M=np.array([views[i].R for i in ids[:,0]])
  tr=np.array([views[i].t for i in ids[:,0]])
  obs=np.array([views[i].rays(q)[0]@views[i].R.T for (i,j),q in zip(ids,m)])
  obs=obs[:,:2]/obs[:,2:]
  def fun(x):
   R,t=transform(x);Y=(X[ids[:,1]]-t)@R
   v=np.einsum('ij,ikj->ik',Y,M)+tr
   return ((v[:,:2]/v[:,2:]-obs)*fac[:,None]).ravel()
  sol=least_squares(fun,x,loss='soft_l1',f_scale=max(lim*.1,.7))
  x=sol.x
  d=np.linalg.norm(fun(x).reshape(-1,2),axis=1)
  print(round(lim,1),len(m),len(set(ids[:,1])),np.round(np.percentile(d,[25,50,90]),3),np.round(x,3))
 R,t=transform(x)
 item=dict(R=R.tolist(),t=t.tolist(),groups=groups,kind='direct_ring_reprojection',scale=1.,convention='X_A = R @ X_B + t',count_images=len(keys),observations=len(ids),markers=len(set(ids[:,1])),median_px=float(np.median(d)),p90_px=float(np.percentile(d,90)),matches=[dict(key=keys[a],dst_id=records[b]['id'],uv=q.tolist(),d_px=round(z,3)) for (a,b),q,z in zip(ids,m,d)])
 return item
if __name__=='__main__':
 groups=sys.argv[1:]
 result=refine(groups,read_transform(groups[0]))
 name='B'+'_'.join(groups)+'_direct.json'
 (home/name).write_text(json.dumps(result))
 print(name,np.round(result['R'],4),np.round(result['t'],4))
