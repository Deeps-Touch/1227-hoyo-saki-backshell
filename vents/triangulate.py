"""Reconstruct 3D candidates from multi-view observations on a calibrated turntable. All positions in mm."""
from observe import home, np, cv, Path, json, sys, os, csv
from scipy.spatial import cKDTree
from scipy.spatial.distance import cdist
from itertools import combinations
def unit(v):
 return v/np.maximum(np.linalg.norm(v,axis=-1,keepdims=True),1e-15)
def angle(a,b):
 return np.rad2deg(np.arccos(np.clip(np.sum(unit(a)*unit(b),axis=-1),-1.,1.)))
class Camera:
 def __init__(self,key,pose):
  self.key=key
  self.K=np.array(pose['K'],float).reshape(3,3)
  self.R=np.array(pose['R'],float).reshape(3,3)
  self.t=np.array(pose['t'],float).ravel()
  self.dist=np.array(pose.get('dist',[0]*5),float).ravel()
  self.center=-self.R.T@self.t
  self.rot=cv.Rodrigues(self.R)[0]
  self.f=self.K[0,0]
 def rays(self,uv):
  p=cv.undistortPoints(np.asarray(uv,dtype=float).reshape(-1,1,2),self.K,self.dist).reshape(-1,2)
  return unit(np.column_stack((p,np.ones(len(p))))@self.R)
 def project(self,X):
  return cv.projectPoints(np.asarray(X,dtype=float).reshape(-1,3),self.rot,self.t,self.K,self.dist)[0].reshape(-1,2)
def load_views(cams,groups,kind):
 views=[]
 for key,data in sorted(cams.items()):
  if key.split('/')[0] not in groups: continue
  obfile=home/'obs'/(key+'.json')
  if not obfile.exists():continue
  obs=json.loads(obfile.read_text())[kind]
  if not len(obs):continue
  cam=Camera(key,data)
  cam.obs=obs
  cam.uv=np.array([q['p'] for q in obs],float)
  cam.good=np.array([q['q']>=(.014 if kind=='vents' else 8.) and (max(q['bbox'])>=38 if kind=='vents' else True) for q in obs])
  cam.d=cam.rays(cam.uv)
  cam.angcenter=unit(cam.center-np.array([0,0,180]))
  views.append(cam)
 return views
def seeds(views,ring=False):
 out=[]
 # limit number of triangulation pairs per image when many heights available
 var=max(len(views)//125,1)
 for ia,a in enumerate(views):
  if ia%var:continue
  for ib in range(ia+1,len(views),var):
   b=views[ib]
   if abs(a.angcenter@b.angcenter)>.926:continue
   # epipolar distance and least-squares closest point on each ray
   if abs(a.angcenter@b.angcenter)<.36 and not ring: continue
   da=a.d[a.good]; db=b.d[b.good]
   delta=b.center-a.center
   D=np.clip(da@db.T,-.999999,.999999)
   hd=da@delta; vd=db@delta
   alpha=(hd[:,None]-vd*D)/(1-D**2)
   beta=alpha*D-vd
   X=a.center+da[:,None,:]*alpha[:,:,None]
   Y=b.center+db[None,:,:]*beta[:,:,None]
   err=np.sum((X-Y)**2,axis=-1)
   keep=(err<(.85 if ring else 1.55)**2)&(np.abs(X[:,:,0])<165)&(np.abs(X[:,:,1])<165)&(X[:,:,2]>-10)&(X[:,:,2]<370)
   if np.any(keep):out.append((X[keep]+Y[keep])*.5)
 if not out:return np.empty((0,3))
 return np.vstack(out)
def initial_clusters(seeds,ring):
 if not len(seeds):return seeds
 k=cKDTree(seeds)
 rad=1.85 if ring else 2.8
 count=k.query_ball_point(seeds,rad,return_length=True)
 order=np.argsort(-count)
 used=np.zeros(len(seeds),bool)
 clusters=[]
 for i in order:
  if count[i]<3:break
  if used[i]:continue
  idx=k.query_ball_point(seeds[i],rad)
  center=np.median(seeds[idx],axis=0)
  clusters.append(center)
  used[k.query_ball_point(center,4.8 if ring else 8.)]=1
 return np.array(clusters)
def reproj(X,views):
 dists=[]; ids=[]
 for cam in views:
  uv=cam.project(X)
  d=cdist(uv,cam.uv)
  ids.append(np.argmin(d,axis=1))
  dists.append(np.min(d,axis=1))
 return np.array(dists).T,np.array(ids).T
def fit(X,views,kind):
 ring=kind=='rings'
 for itr,th in enumerate([11.,7.,5.,4.] if ring else [15.,11.,8.,7.]):
  if not len(X):return []
  dist,ids=reproj(X,views)
  out=[]
  for i,p in enumerate(X):
   idx=np.flatnonzero(dist[i]<th)
   if len(idx)<4:continue
   C=np.array([views[j].center for j in idx])
   ray=np.array([views[j].d[ids[i,j]] for j in idx])
   quality=np.array([views[j].obs[ids[i,j]]['q'] for j in idx])
   A=np.eye(3)-ray[:,:,None]*ray[:,None,:]
   w=np.clip(quality/(25. if ring else .035),.25,1)*1/(1+(dist[i,idx]/(.48*th))**2)
   A*=w[:,None,None]
   center=np.linalg.solve(A.sum(0),np.einsum('ijk,ik->j',A,C))
   if np.linalg.norm(center-p)<7.5:out.append(center)
  X=np.array(out)
 if not len(X):return []
 dist,ids=reproj(X,views)
 tracks=[]
 for i,p in enumerate(X):
  idx=np.flatnonzero(dist[i]<th)
  if len(idx)<4:continue
  ray=np.array([views[j].d[ids[i,j]] for j in idx])
  obs=[dict(key=views[j].key,index=int(ids[i,j]),err=round(dist[i,j],3)) for j in idx]
  quality=np.array([views[j].obs[ids[i,j]]['q'] for j in idx])
  spread=float(np.rad2deg(np.arccos(np.clip(np.min(np.abs(ray@ray.T)),0.,1.))))
  qmid=np.median(quality)
  nhigh=int((quality>=(9 if ring else .019)).sum())
  if nhigh<2 or spread<11:continue
  q=len(idx)+.85*nhigh+min(1.,spread/34.)*2-.8*np.median(dist[i,idx])
  tracks.append(dict(center=np.round(p,4).tolist(),n=len(idx),high=nhigh,score=round(q,2),median_px=round(np.median(dist[i,idx]),3),qmid=round(qmid,4),baseline=round(spread,1),obs=obs))
 kept=[]
 for track in sorted(tracks,key=lambda t:-t['score']):
  if any(np.linalg.norm(np.subtract(t['center'],track['center']))<(4.8 if ring else 12) for t in kept):continue
  kept.append(track)
 return kept
def solve(cams,groups,kind):
 ring=kind=='rings'
 views=load_views(cams,groups,kind)
 if len(views)<4:return []
 v=seeds(views,ring)
 p=initial_clusters(v,ring)
 sol=fit(p,views,kind)
 print(kind,'views',len(views),'seed',len(v),'clusters',len(p),'tracks',len(sol),'med px',round(np.median([s['median_px'] for s in sol]),3),flush=True)
 return sol
def export(cams,groups,name):
 out={}
 for kind in ('vents','rings'):
  out[kind]=solve(cams,groups,kind)
  with (home/(name+'_'+kind+'.csv')).open('w',newline='') as f:
   w=csv.writer(f); w.writerow(['id','x','y','z','support','good','median_px','qmed','baseline_deg'])
   for i,s in enumerate(out[kind]):w.writerow([i,*s['center'],s['n'],s['high'],s['median_px'],s['qmid'],s['baseline']])
 (home/(name+'_tracks.json')).write_text(json.dumps(out))
 return out
if __name__=='__main__':
 import argparse
 p=argparse.ArgumentParser()
 p.add_argument('--poses',default=str(home.parent/'pose'/'cameras.json'))
 p.add_argument('--groups',default='214,215,216,217')
 p.add_argument('--name',default='A')
 p.add_argument('--single',action='store_true')
 args=p.parse_args()
 cams=json.loads(Path(args.poses).read_text())
 groups=args.groups.split(',')
 if args.single:
  for g in groups:export(cams,[g],g)
 export(cams,groups,args.name)
