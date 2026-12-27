"""Refine turns using physical markers on the object. No imputed step is published as a measurement."""
from hull import *
from scipy.optimize import least_squares
from scipy.spatial.distance import cdist
from scipy.spatial.transform import Rotation as Rot
from angles import data
import csv,shutil
def rz(t):
 return Rot.from_euler('z',t,degrees=True).as_matrix()
def solve_group(G,J,rows,tagpoints,group,rigid=None):
 pts=read_csv('vents/A_validated_rings.csv')
 keep=(pts['good']>=5)&(pts['median_px']<1.8)
 X=xyz(pts[keep])
 if rigid is not None:X=X@rigid[:3,:3].T+rigid[:3,3]
 keys=[k for k in G if k.startswith(group+'/')]
 obs=[];tags=[]
 for k in keys:
  ob=json.load(open('vents/obs/'+k+'.json'))['rings']
  obs.append(np.asarray([v['p'] for v in ob if v['q']>6]).reshape(-1,2))
  tg=json.load(open('source/'+k+'.json'))['tags']
  tags.append([(np.array(tagpoints[m]),np.array(p)) for m,p in tg.items() if m in tagpoints])
 K,d,R,t=G[keys[0]];K=K.copy()
 angles=np.array([J[k]['angle'] for k in keys]);n=len(keys)
 v0=np.r_[Rot.from_matrix(R).as_rotvec(),t,K[0,0],angles]
 sig=np.r_[.035,.035,.035,30,30,70,130,[.22 if len(q) else 40 for q in tags]]
 # Group pose and all per-frame turntable angles. The same object-frame marks must agree across all photographs.
 def transform(v):
  k=K.copy();k[0,0]=k[1,1]=v[6]
  return k,d,Rot.from_rotvec(v[:3]).as_matrix()@rz(-v[7:]),v[3:6]
 def nearest(c,uv,cut):
  if len(uv)==0:return [],[]
  D=cdist(project(X,c),uv);ii,jj=np.where(D<cut)
  order=np.argsort(D[ii,jj]);used=set();u=[];q=[]
  for j in order:
   if ii[j] in u or jj[j] in used:continue
   u.append(ii[j]);used.add(jj[j]);q.append(jj[j])
  return u,q
 v=v0.copy();M=[]
 for it,dist in enumerate([24.,12.,6.,4.,3.5]):
  k,d,U,T=transform(v)
  pairs=[];fr=[];coords=[];target=[];sw=[];bases=[]
  for i in range(n):
   c=(k,d,U[i],T)
   if it==0 and len(tags[i])==0:
    def angle_loss(x):
     D=cdist(project(X,(k,d,U[i]@rz(-x),T)),obs[i])
     return -np.sum(np.exp(-np.min(D,axis=1)**2/180))+.0001*x*x
    shift=min(np.arange(-16,16.01,.2),key=angle_loss)
    v[7+i]+=shift;c=(k,d,U[i]@rz(-shift),T)
   ii,jj=nearest(c,obs[i],dist)
   pairs.append((ii,jj));fr.extend([i]*len(ii));coords.extend(X[ii]);target.extend(obs[i][jj]);sw.extend([1.]*len(ii))
   for pos,uv in tags[i]:
    coords.extend(pos);target.extend(uv);fr.extend([i]*4);sw.extend([1.4]*4)
  coords=np.array(coords);target=np.array(target);fr=np.array(fr);sw=np.array(sw)
  def obj(x):
   k,d,U,T=transform(x)
   Xc=np.einsum('nij,nj->ni',U[fr],coords)+T;uv=Xc[:,:2]/Xc[:,2:3]
   rr=np.sum(uv**2,axis=1);pred=k[:2,2]+uv*k[0,0]*(1+rr*(d[0]+d[1]*rr))[:,None]
   return np.r_[((pred-target)*sw[:,None]).ravel(),(x-v0)/sig]
  res=least_squares(obj,v,loss='soft_l1',f_scale=max(1.,dist*.24),max_nfev=27,x_scale='jac')
  v=res.x
 k,d,U,T=transform(v)
 A=v[7:]-v[7];rep=[]
 for i,name in enumerate(keys):
  c=(k,d,U[i],T);G[name]=c
  ii,jj=pairs[i]
  errs=np.linalg.norm(project(X[ii],c)-obs[i][jj],axis=1) if ii else np.array([])
  tagerr=[np.linalg.norm(project(world,c)-pix,axis=1) for world,pix in tags[i]]
  med=float(np.median(errs)) if len(errs) else None
  J[name].update(K=k.tolist(),R=U[i].tolist(),t=T.tolist(),angle=A[i],rings=len(ii),ring_px=med,err=float(np.median(tagerr)) if tagerr else None,method='joint' if tagerr else 'rings')
  rep.append([name,len(ii),med,len(tagerr),A[i],A[i]-angles[i]])
 print(group,'f',v[6].round(2),'dip',-np.degrees(np.arcsin(U[0,2,2])).round(2),'span',A[-1].round(3),'mean step',np.diff(A).mean().round(3),'step range',np.round([np.diff(A).min(),np.diff(A).max()],3),'ring counts',min(r[1] for r in rep),np.median([r[1] for r in rep]),'median px',np.median([r[2] for r in rep if r[2] is not None]))
 return rep
if __name__=='__main__':
 inp=Path(sys.argv[1]);out=Path(sys.argv[2]);out.mkdir(exist_ok=True)
 G=camdata(inp/'cameras.json');J=json.load(open(inp/'cameras.json'));tg=json.load(open(inp/'tag_xyz.json'))
 reports=[]
 for grp in sys.argv[3:]:reports.extend(solve_group(G,J,None,tg,grp))
 (out/'cameras.json').write_text(json.dumps(J))
 with open(out/'recovered.csv','w',encoding='utf-8-sig',newline='') as f:
  w=csv.writer(f);w.writerow(['name','rings','ring_px','ntags','angle','delta_to_seed']);w.writerows(reports)
 for name in ['fit.json','tag_xyz.json','frames.csv']:shutil.copyfile(inp/name,out/name)
