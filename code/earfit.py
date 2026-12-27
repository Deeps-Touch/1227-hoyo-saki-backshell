"""Refine terminal radius and edge height on both raised lobes by image-plane silhouette residuals."""
from surface import *
import csv,gzip
sys.path.insert(0,str(Path('validation/libs').resolve()))
from embreex import rtcore_scene,mesh_construction
def rows(model,table,cams):
 C=camdata(cams);a=np.fromfile(model,dtype=[('n','<f4',(3,)),('v','<f4',(3,3)),('a','<u2')],offset=84)
 v=np.ascontiguousarray(a['v'].reshape(-1,3));f=np.arange(len(v),dtype='i').reshape(-1,3)
 S=rtcore_scene.EmbreeScene();mesh=mesh_construction.TriangleMesh(S,v,f)
 q={}
 with gzip.open(table,'rt',encoding='utf-8-sig') as handle:
  for name,x,y,ok,u,w,d,b in list(csv.reader(handle))[1:]:
   if ok=='keep':q.setdefault(name,[]).append([float(s) for s in [x,y,u,w,d,b]])
 data=[]
 for name,r in q.items():
  c=C[name];z=np.array(r);d=z[:,4]
  normal=(z[:,2:4]-z[:,:2])/np.where(abs(d)<.025,100,d)[:,None]
  unit=rays(z[:,:2]-.17*normal,c)
  o=center(c)
  hit=S.run(np.broadcast_to(o,unit.shape).astype('f'),unit.astype('f'),output=True)
  good=(hit['primID']>=0)&(abs(d)>.025)
  X=o+hit['tfar'][good,None]*unit[good];T,A,R=sph(X)
  ii=(X[:,2]>236)&(abs(z[good,5])<4)&(((A>347)|(A<44))|((A>75)&(A<127)))
  if ii.any():
   Y=X[ii];n=normal[good][ii]
   J=np.stack([np.sum((project(Y+e*.01,c)-project(Y,c))*n,axis=1)*100 for e in np.eye(3)],1)
   data.append(np.c_[Y,J,d[good][ii],np.full(len(Y),int(name[4:]))])
 return np.vstack(data)
def solve(g,Z,summary):
 X,J,d,b=Z[:,:3],Z[:,3:6],Z[:,6],Z[:,7];t,a,r=sph(X);edge=g.rim(a)
 keep=(edge-t<16)&(t-edge<3)&(np.abs(r-g.radial(t,a))<6.)
 X,J,d,b,t,a,r,edge=[v[keep] for v in (X,J,d,b,t,a,r,edge)]
 n=g.W;i=np.floor(a/g.step).astype(int);w,j=basis(a/g.step)
 def periodic(u):
  return sp.csr_matrix(((w*u[:,None]).ravel(),(j%n).ravel(),np.arange(len(w)+1)*4),shape=(len(w),n))
 er=axis(t,a)
 ez=(g.point(t+.05,a)-g.point(t-.05,a))/.1
 ramp=np.exp(-np.maximum(edge-t,0)**2/58.)
 f=np.clip((1.6-(edge-t))/1.45,0,1)
 J0=(J*er).sum(1)*ramp;J1=(J*ez).sum(1)*f
 M=sp.hstack([periodic(J0),periodic(J1)]).tocsr()
 G=sp.eye(n,format='csr');P=G[(np.arange(n)+1)%n]+G[(np.arange(n)-1)%n]-2*G
 L=sp.block_diag([P.T@P*78+G*22,P.T@P*96+G*58])
 fit=(b%4!=0)
 e=d.copy()
 for k in range(10):
  weights=(1/np.sqrt(1+(e/1.8)**2))*fit
  A=M.T@sp.diags(weights)
  sol=spsolve((A@M+L).tocsc(),A@d)
  e=d-M@sol
 for f0 in (fit,~fit):
  print('count',sum(f0),'initial and predicted px',np.quantile(abs(d[f0]),[.5,.9,.95]).round(3),np.quantile(abs(e[f0]),[.5,.9,.95]).round(3))
 vals=sol.reshape(2,n);print('delta mm/deg',np.round(np.quantile(vals,[0,1],axis=1),3))
 vals[0]=np.clip(vals[0],-1.55,1.55);vals[1]=np.clip(vals[1],-.85,.85)
 np.savetxt(summary,np.c_[np.arange(n)*g.step,vals.T],fmt='%.4f',delimiter=',',header='az_deg,dR_mm,dt_deg',comments='')
 return vals
def apply(g,values):
 u,v=values
 t=(np.arange(g.H)-1)*g.step;a=np.arange(g.W)*g.step
 f=np.exp(-np.maximum(g.rim(a)[None,:]-t[:,None],0)**2/58.)
 g.R+=((1.075*u[None,:])*f).ravel()
 a=np.arange(len(g.edge))*360./len(g.edge)
 w,j=basis(a/g.step);g.edge+=(w*v[j%len(v)]).sum(1)
 return g
if __name__=='__main__':
 p=Path(sys.argv[1]);p.mkdir(exist_ok=True)
 g=Skin.load('fine/model.npz')
 Z=rows('candidate02/photo_frame/back.stl','compare/candidate/outline_samples.csv.gz','pose/cameras.json')
 vals=solve(g,Z,p/'tip_delta.csv')
 apply(g,vals).save(p/'model.npz')

