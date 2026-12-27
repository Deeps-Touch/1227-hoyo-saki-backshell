"""Object-to-disk registration with independent ring, aperture and tag reprojection losses."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
from recover import *
import time
def solve(folder,target,groups,transform,allow_ba=True):
 target=Path(target);target.mkdir(exist_ok=True)
 J=json.load(open(Path(folder)/'cameras.json'));tg=json.load(open(Path(folder)/'tag_xyz.json'))
 G=camdata(Path(folder)/'cameras.json')
 pts=read_csv('vents/A_validated_rings.csv')
 X=xyz(pts[(pts['good']>=5)&(pts['median_px']<1.8)&(pts['side']=='outside')])
 V=json.load(open('vents/A69_cad.json'));Y=np.array([i['center'] for i in V]);N=np.array([i['n'] for i in V])
 W=np.vstack([X,Y]);width=len(X)
 data=json.load(open(transform));U=np.array(data['R']);D=np.array(data['t'])
 Z=(W-D)@U
 comp={};results=[]
 for g in groups:
  keys=sorted([k for k in G if k.startswith(g+'/')]);assert keys
  ns=len(keys);K,d,R,T=G[keys[0]]
  Q=np.array([J[k]['angle'] for k in keys]);tag=[];obs=[]
  for name in keys:
   t=json.load(open('source/'+name+'.json'))['tags']
   tag.append([(np.array(tg[k]),np.array(x)) for k,x in t.items() if k in tg])
   v=json.load(open('vents/obs/'+name+'.json'))
   obs.append([np.array([r['p'] for r in v[m] if m=='vents' or r['q']>6]).reshape(-1,2) for m in ['rings','vents']])
  a0=np.r_[Rot.from_matrix(R).as_rotvec(),T,K[0,0],Q]
  a=a0.copy()
  prior=a0.copy();prior[6]=6060
  sigma=np.r_[.055,.055,.055,35,35,110,90,[.24 if len(t)>=1 else 45 for t in tag]]
  if not tag[0]:sigma[7]=.005
  def camera(x):return Rot.from_rotvec(x[:3]).as_matrix()@rz(-x[7:]),x[3:6],x[6]
  def pix(p,f):
   q=p[...,:2]/p[...,2:];rr=np.sum(q*q,-1,keepdims=True)
   return q*(f*(1+rr*(d[0]+d[1]*rr)))+K[:2,2]
  def sweep(x,threshold):
   # Seed missing angular degrees by a dense image-space match of many projected apertures.
   M,t,f=camera(x)
   for i in range(ns):
    if len(tag[i]) or not len(obs[i][1]):continue
    deltas=np.arange(-threshold,threshold+.04,.12)
    B=M[i]@rz(-deltas)
    v=pix(Z[width:]@B.transpose(0,2,1)+t,f)
    from scipy.spatial import cKDTree
    r=cKDTree(obs[i][1]).query(v)[0]
    quality=np.exp(-(r/11.)**2).sum(1)-.0005*deltas**2
    x[7+i]+=deltas[np.argmax(quality)]
  def associate(x,cut):
   M,t,f=camera(x);P=pix(Z@M.transpose(0,2,1)+t,f)
   co=[];gt=[];ids=[];wt=[];kind=[]
   for j in range(ns):
    for xyz1,uv in tag[j]:
     co.extend(xyz1);gt.extend(uv);ids.extend([j]*4);wt.extend([1.6]*4);kind.extend([0]*4)
    for mode,(start,end) in enumerate([(0,width),(width,len(Z))]):
     if not len(obs[j][mode]):continue
     B=cdist(P[j,start:end],obs[j][mode]);ii=B.argmin(1)
     take=np.flatnonzero((B[np.arange(len(ii)),ii]<cut*(1 if mode==0 else 1.6))&(B.argmin(0)[ii]==np.arange(len(ii))))
     co.extend(Z[start+take]);gt.extend(obs[j][mode][ii[take]]);ids.extend([j]*len(take));wt.extend([1.0 if mode==0 else .24]*len(take));kind.extend([mode+1]*len(take))
   return map(np.asarray,(co,gt,ids,wt,kind))
  for it,cut in enumerate([26,20,12,8,6,5,4.4,4.]):
   if it in [0,2]:sweep(a,28 if it==0 else 4)
   b,y,ids,wt,kind=associate(a,cut)
   def residual(x):
    M,t,f=camera(x)
    return pix(np.einsum('nij,nj->ni',M[ids],b)+t,f)-y
   def cost(x):return np.r_[(residual(x)*wt[:,None]).ravel(),(x-prior)/sigma]
   out=least_squares(cost,a,loss='soft_l1',f_scale=max(.72,cut*.15),max_nfev=16,x_scale='jac')
   a=out.x
   if it in [0,3,7]:
    err=np.linalg.norm(residual(a),axis=1)
    print(g,it,'lens',round(a[6],1),'errors tag/ring/vent',[(int((kind==k).sum()),round(float(np.median(err[kind==k])),2)) for k in range(3) if (kind==k).any()],'min,med,max',np.quantile(np.diff(a[7:]),[0,.5,1]).round(3),flush=True)
  M,t,f=camera(a);K=K.copy();K[0,0]=K[1,1]=f
  A=a[7:]-a[7]
  for i,k in enumerate(keys):
   vals=[err[(ids==i)&(kind==j)] for j in range(3)]
   st=[float(np.median(v)) if len(v) else None for v in vals]
   nr,nv=len(vals[1]),len(vals[2]);e=st[1]
   J[k].update(K=K.tolist(),R=M[i].tolist(),t=t.tolist(),angle=A[i],rings=nr,vents=nv,vent_px=st[2],ring_px=e,method='tag+object' if tag[i] else 'object')
   results.append([k,round(A[i],5),len(tag[i]),nr,nv,*st])
   r=M[i]@U.T
   comp[k]=dict(J[k],R=r.tolist(),t=(t-r@D).tolist())
  print('counts minima',np.min([r[3:5] for r in results[-ns:]],axis=0),'span',round(A[-1],4),'coverage',ns)
 (target/'cameras.json').write_text(json.dumps(J))
 (target/'aligned.json').write_text(json.dumps(comp))
 (target/'initial_bridge.json').write_text(json.dumps(dict(R=U.tolist(),t=D.tolist(),source=transform),indent=2))
 with open(target/'fit.csv','w',encoding='utf-8-sig',newline='') as f:
  w=csv.writer(f);w.writerow('key angle tags rings vents tag_px ring_px vent_px'.split());w.writerows(results)
if __name__=='__main__':solve(sys.argv[1],sys.argv[2],sys.argv[4:],sys.argv[3])
