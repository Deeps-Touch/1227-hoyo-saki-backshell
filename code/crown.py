"""Local polar correction using measured silhouettes near the previously unseen vertex.
The three recent rings were captured with the exterior uppermost. The low-angle silhouettes
resolve a small convex cap. Use a smooth shared chart at the singular vertex and fade the
correction away before the lock/rim regions. Hold out every fifth photograph.
"""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
from surface import *
def chart(t,a):
 t,a=np.broadcast_arrays(t,a)
 x,y=axis(t,a)[...,:2].reshape(-1,2).T/.36
 r2=x*x+y*y
 w=np.clip((30.-np.abs(t.ravel()))/15.,0.,1.)
 w=w*w*(3.-2.*w)
 return np.column_stack([np.ones_like(x),x,y,x*x,y*y,x*y,x**3,x*y*y,y*x*x,y**3,r2*r2])*w[:,None]
def solve(src,folder,out,ref):
 p=Path(out);p.mkdir(exist_ok=True,parents=True)
 g=Skin.load(src+'/model.npz');anchor=Skin.load(ref+'/model.npz')
 D=[];Y=[];V=[];G=[];L=[]
 for i in (223,224,225):
  z=np.load(Path(folder)/(str(i)+'.npy'))
  X=z[:,:3];t,a,r=sph(X)
  jp=(z[:,3:6]*axis(t,a)).sum(1)*z[:,7]
  e=z[:,6]*z[:,7];fit=anchor.radial(t,a)
  keep=(t<30.)&(jp>.65)&(jp<1.28)&(abs(r-fit)<.33)&(abs(e)<4.25)
  q=t[keep];az=a[keep]
  delta=e[keep]/jp[keep]+fit[keep]-g.radial(q,az)
  D.append(chart(q,az));Y.append(delta);V.append(z[keep,-1].astype(int)%5==0);G+=len(q)*[i];L.append(q)
 d=np.vstack(D);y=np.hstack(Y);test=np.hstack(V);G=np.array(G);L=np.hstack(L)
 coef=np.zeros(d.shape[1])
 for n in range(14):
  scale=[2.,1.,.5,.3,.22,.20][min(n,5)]
  w=(~test)/(1+((y-d@coef)/scale)**2)
  P=d.T*w
  coef=np.linalg.solve(P@d+np.diag([.1,1,1,1,1,2,16,16,16,16,9]),P@y)
 print('radial fit',len(y),coef.round(4))
 rr=d@coef
 for i in (223,224,225):
  k=test&(G==i)
  print(i,'val',int(k.sum()),np.percentile(abs(y[k]),[50,90,95]).round(3),np.percentile(abs(y[k]-rr[k]),[50,90,95]).round(3))
 # Reproject the continuous Cartesian chart into the same cubic spline basis.
 A,T=np.meshgrid(np.arange(0.,360.,2.),np.arange(0.,45.,.5))
 B=g.design(T,A);tgt=chart(T,A)@coef;assert np.max(abs(tgt))<3.9
 Q=g.penalty()
 # Pin the cap value to a common radius across all azimuths.
 F=g.design(np.zeros(90),np.arange(90)*4.)
 M=B.T@B+.006*(Q.T@Q)+.00001*sp.eye(g.L)+1000.*(F.T@F)
 b=B.T@tgt+1000.*(F.T@np.full(90,coef[0]))
 delta=spsolve(M.tocsc(),b)
 delta.reshape(g.H,g.W)[np.arange(g.H)*g.step-g.step>34]=0
 err=B@delta-tgt;print('projection',np.quantile(abs(err),[.5,.95,1]))
 assert abs(err).max()<.12
 g.R+=delta;g.save(p/'model.npz');np.save(p/'crown_delta.npy',delta)
 print('axis',g.radial(np.array([0,4,8,12,16,20,24,28,32]),0.).round(3))
 print('pole range',np.ptp(g.radial(0.,np.arange(360.))))
 cfg=json.load(open('final.json'));cfg.update(surface_dir=out,hole_table='vents/Bcomplete_cad.json')
 (p/'settings.json').write_text(json.dumps(cfg,indent=2))
 state=dict(coef=coef.tolist(),axis_gain=float(coef[0]),active_radius_degrees=30,observations=len(y),test=int(test.sum()),base=src,rays=folder)
 (p/'crown.json').write_text(json.dumps(state,indent=2))
if __name__=='__main__':solve(*sys.argv[1:])
