from angles import *
import os
save_dir=Path(os.environ.get('POSE_DIR','pose'))
save_dir.mkdir(exist_ok=True,parents=True)
from scipy.sparse import coo_matrix,csr_matrix
from scipy.linalg import solve
from scipy.sparse.linalg import spsolve
import contextlib,io,time
from collections import Counter
cv.setNumThreads(1)
# Right-handed coordinate system at the disk, +Z pointing downward internally.
# Each tag has a fixed 6-DoF seat (slight warp of stickers allowed).
def rz(a):
 c,s=np.cos(a),np.sin(a);q=np.zeros(a.shape+(3,3))
 q[...,0,0]=q[...,1,1]=c;q[...,0,1]=-s;q[...,1,0]=s;q[...,2,2]=1
 return q
def posefit(pts,tgt):
 a=pts.mean(0);b=tgt.mean(0);p=pts-a;q=tgt-b
 angle=np.arctan2((p[:,0]*q[:,1]-p[:,1]*q[:,0]).sum(),(p*q).sum())
 return angle,b-rot(angle)@a
def init(g):
 with contextlib.redirect_stdout(io.StringIO()):A,n,M,obs=rect(g)
 ds=data(g);f=ds[0]['lens']*4128/35.9;K=np.array([[f,0,1376],[0,f,2064],[0,0,1]])
 R=(M@K).T
 z=[];sides=[]
 for r in obs:
  qs={}
  for k,xy in r.items():
   a=np.c_[xy,np.ones(4)]@M.T
   qs[k]=a[:,:2]/a[:,2:]
   sides.extend(np.linalg.norm(qs[k]-np.roll(qs[k],1,axis=0),axis=1))
  z.append(qs)
 depth=38.2/np.median(sides)
 # interpolate only to seed missing angles. Final fits use corner observations.
 dt=A[:-1,1];theta=np.deg2rad(np.r_[0,np.cumsum(np.where(np.isfinite(dt),dt,np.nanmedian(dt)))])
 # Fit an arc per ID, with common rotation centre.
 tags=sorted({k for o in z for k in o})
 H=[];b=[]
 for t,r in zip(theta,z):
  for k,p in r.items():
   J=np.zeros((2,2+2*len(tags)));J[:,:2]=np.eye(2);j=2+2*tags.index(k);J[:,j:j+2]=rot(t)
   H.extend(J);b.extend(p.mean(0)*depth)
 x=np.linalg.lstsq(np.array(H),np.array(b),rcond=None)[0]
 q0=x[:2];P={}
 for k in tags:
  P[k]=np.median([(q[k]*depth-q0)@rot(t) for q,t in zip(z,theta) if k in q],axis=0)
 return ds,obs,R,R@np.r_[q0,depth],f,theta,P
def shapes(v):
 v=np.atleast_2d(v)
 m=[];J=[]
 for vv in v:
  r,j=cv.Rodrigues(vv);m.append(r);J.append(j.reshape(3,3,3))
 return np.array(m),np.array(J)
def build(groups):
 inputs=[];allP={};cams=[];ids=[];angles=[];lenses=[];first=[];lensx=[];frames=[]
 for j,g in enumerate(groups):
  ds,obs,R,T,f,theta,P=init(g)
  keys=sorted(set(allP)&set(P))
  if j:
   assert len(keys)>1
   a,_=posefit(np.vstack([allP[k] for k in keys]),np.vstack([P[k] for k in keys]))
  else:a=0
  for k in P:allP.setdefault(k,P[k]@rot(a))
  cams.append(np.r_[Rot.from_matrix(R).as_rotvec(),T,f]);lenses.append(f)
  first.append(len(ids))
  for i,row in enumerate(obs):
   for k,p in row.items():inputs.append((j,len(ids),k,p))
   angles.append(theta[i]+a);ids.append(g+'/'+ds[i]['num']);frames.append(j)
 tags=sorted(allP);obj=np.array([[-1,-1,0],[1,-1,0],[1,1,0],[-1,1,0]])*19.10
 tagpar=[]
 for k in tags:
  a,q=posefit(obj[:,:2],allP[k])
  tagpar.append(np.r_[0.,0.,a,q,0.])
 ci,vi,k,p=zip(*inputs);ti=np.array([tags.index(t) for t in k]);ci=np.array(ci);vi=np.array(vi);uv=np.array(p)
 n,m,r=len(groups),len(tags),len(ids)
 x0=np.r_[np.ravel(cams),np.ravel(tagpar),angles,[0.,0.,0.,0.]]
 s0=7*n;s1=s0+6*m;s2=s1+r
 sig=np.r_[np.tile([.15,.15,.08,70,70,140,190],n),np.tile([.04,.04,.25,15,15,1.5],m),np.full(r,100.),[.06,.15,14,14]]
 sig[s1+np.array(first)]=.00001
 inds=np.c_[7*ci[:,None]+np.arange(7),s0+6*ti[:,None]+np.arange(6),(s1+vi)[:,None],np.tile(s2+np.arange(4),(len(vi),1))]
 ii=np.repeat(np.arange(uv.size),inds.shape[1]);jj=np.repeat(inds,8,axis=0).ravel()
 def unpack(x):return x[:s0].reshape(n,7),x[s0:s1].reshape(m,6),x[s1:s2],x[s2:]
 def pred(x,jac=False):
  cp,tp,th,dp=unpack(x);k1,k2,dx,dy=dp
  R,JR=shapes(cp[:,:3]);U,JU=shapes(tp[:,:3])
  P=(obj@U.transpose(0,2,1)+tp[:,None,3:])[ti]
  Q=rz(th[vi]);B=P@Q.transpose(0,2,1);C=R[ci]
  X=B@C.transpose(0,2,1)+cp[ci,None,3:6]
  f=cp[ci,None,6,None];z=X[:,:,2:];y=X[:,:,:2]/z
  rr=(y*y).sum(2,keepdims=True);d=1+rr*(k1+rr*k2)
  err=f*d*y+[1376+dx,2064+dy]-uv
  if not jac:return err
  I=np.broadcast_to(np.eye(2),y.shape+(2,))
  J=(f/z)[...,None]*(d[...,None]*I+(2*k1+4*k2*rr)[...,None]*y[...,None]*y[:,:,None,:])
  J=np.concatenate([J,(-J@y[...,None])],3)
  JQ=J@C[:,None];JT=JQ@Q[:,None]
  Jcam=J@np.einsum('naji,nki->nkja',JR[ci],B)
  Jtag=JT@np.einsum('naji,ki->nkja',JU[ti],obj)
  Ja=(-JQ[:,:,:,0]*B[:,:,1:2]+JQ[:,:,:,1]*B[:,:,:1])
  J0=np.concatenate([Jcam,J,(d*y)[...,None],Jtag,JT,Ja[...,None],(f*y*rr)[...,None],(f*y*rr**2)[...,None],I],axis=-1)
  return err,coo_matrix((J0.ravel(),(ii,jj)),shape=(uv.size,len(x))).tocsr()
 x=x0.copy();lam=.0004
 for it in range(38):
  e,J=pred(x,True)
  scale=max(.65,min(20,np.median(abs(e))*2.7))
  loss=lambda e,p:float(2*scale**2*np.log1p((e/scale)**2).sum()/2+np.sum(((p-x0)/sig)**2))
  w=1/(1+(e.ravel()/scale)**2)
  JT=J.T.tocsr();M=JT@J.multiply(w[:,None]);b=JT@(e.ravel()*w)+(x-x0)/sig**2
  before=loss(e,x)
  for retry in range(12):
   T=M.copy();T.setdiag(M.diagonal()*(1+lam)+1/sig**2)
   step=spsolve(T.tocsc(),-b)
   nextx=x+step;cost=loss(pred(nextx),nextx)
   if cost<before:break
   lam*=5
  if cost>=before:break
  x=nextx;lam=max(1e-10,lam*.31)
  if not it%4:print('iter',it,'med(px)',round(np.median(np.linalg.norm(e,axis=2)),3),'lens',unpack(x)[0][:,6].round(1),unpack(x)[-1].round(4),flush=True)
  if abs(cost-before)/before<1e-9:break
 cp,tp,th,dp=unpack(x);err=pred(x);E=np.linalg.norm(err,axis=-1)
 R=shapes(cp[:,:3])[0];U=shapes(tp[:,:3])[0]
 S=np.diag([1.,-1.,-1.]);C={};table=[];report=[]
 txyz=(obj@U.transpose(0,2,1)+tp[:,None,3:])@S
 (save_dir/'tag_xyz.json').write_text(json.dumps({k:p.tolist() for k,p in zip(tags,txyz)},indent=1))
 for j,g in enumerate(groups):
  p=cp[j];K=[[p[6],0,1376+dp[2]],[0,p[6],2064+dp[3]],[0,0,1.]];dist=[dp[0],dp[1],0.,0.,0.]
  ix=np.where(np.array(frames)==j)[0];a=np.degrees(th[ix]);A=a-a[0]
  diff=np.diff(A);tail=360-A[-1]
  tilt=float(np.degrees(np.arcsin(R[j,2,2])));center=-R[j].T@p[3:6]
  rr=dict(group=g,n=len(ix),lens_px=p[6],dip=tilt,z_mm=-center[2],radius_mm=np.linalg.norm(center[:2]),step_mean=diff.mean(),step_median=np.median(diff),step_min=diff.min(),step_max=diff.max(),span=A[-1],remainder=tail,median_px=np.median(E[ci==j]),p95_px=np.quantile(E[ci==j],.95),first_azimuth=a[0])
  print(g,*(f'{k}={v:.3f}' for k,v in rr.items() if k not in ['group','n']),flush=True);report.append(rr)
  for l,i in enumerate(ix):
   r=R[j]@rz(np.array(th[i]))@S;t=p[3:6]
   n=int((vi==i).sum());e=np.median(E[vi==i]) if n else None
   C[ids[i]]=dict(K=K,dist=dist,R=r.tolist(),t=t.tolist(),angle=float(A[l]),n=n,err=e)
   table.append([g,ids[i][-4:],round(A[l],4),round(a[l]%360,4),round(diff[l] if l<len(diff) else tail,4),n,round(e,4) if n else '',int(l==len(diff))])
 Path((save_dir/'cameras.tmp')).write_text(json.dumps(C));Path((save_dir/'cameras.tmp')).replace((save_dir/'cameras.json'))
 Path((save_dir/'fit.json')).write_text(json.dumps(dict(groups=report,dist=dp.tolist(),tags=tags,tag_pose=tp.tolist(),tag_edge_mm=38.2),indent=2))
 with open((save_dir/'frames.csv'),'w',encoding='utf-8-sig',newline='') as f:
  w=csv.writer(f);w.writerow(['group','frame','from_first_deg','board_deg','next_gap_or_uncovered_deg','ntags','median_px','to_start']);w.writerows(table)
if __name__=='__main__':build(sys.argv[1:])

