"""Robust normal adjustment from photographed edges, excluding mounts and noisy background. Units mm."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
from surface import *
def refine(samples,current,vents,folder):
 p=Path(folder);p.mkdir(exist_ok=True)
 g=Skin.load(current+'/model.npz')
 files=sorted(Path(samples).glob('*.npy'))
 A=[];B=[];W=[];test=[];groups=[]
 for f in files:
  z=np.load(f);X=z[:,:3];J=z[:,3:6];d=z[:,6]*z[:,7];s=z[:,7]
  t,a,r=sph(X)
  jp=np.sum(J*axis(t,a),axis=1)*s
  dz=g.rim(a)-t
  out=r-g.radial(t,a)
  keep=(np.abs(d)<3.6)&(jp>.53)&(jp<1.44)&(np.abs(out)<.52)&(dz>.8)
  t,a,d,jp,dz=[v[keep] for v in (t,a,d,jp,dz)]
  w=np.clip((dz-1)/6,0,1)
  # Hold out every fifth frame for testing each correction. The rim has its own fit.
  val=z[keep,-1].astype(int)%5==0
  A.append(g.design(t,a).multiply(jp[:,None]))
  B.append(d);W.append(w);test.append(val);groups.append(np.full(len(d),int(f.stem)))
 design=sp.vstack(A).tocsr();y=np.hstack(B);w=np.hstack(W);test=np.hstack(test);groups=np.hstack(groups)
 C,sub=controls(current);q=C[:,0];a=C[:,1];gap=C[:,2]-g.radial(q,a)
 # The outer ring centres are on stickers, slightly proud of the plastic.
 # Anchor the normal changes at the actual marker and locking planes; preserve the arbitrary plate over concealed screws.
 v=json.load(open(vents));n=len(v)
 wt=np.zeros(len(a));wt[:len(sub['outer'][0])]=12;wt[-24:]=120
 wt[-24-n:-24]=np.array([5 if k.get('grade')=='dual' else 1 for k in v])
 gap=np.clip(gap,-.68,.68);gap[-24:]=0
 M=g.design(q,a)
 P=g.penalty();G=P.T@P*.95+sp.eye(g.L)*2.5+M.T@sp.diags(wt)@M;c=M.T@(gap*wt)
 e=y.copy()
 for k in range(7):
  weight=(w*(~test))/(1+(e/(.58 if k==0 else .36))**2)
  D=design.T@sp.diags(weight)
  adjust=spsolve((D@design+G).tocsc(),D@y+c)
  e=y-design@adjust
 coarse=adjust.reshape(g.H,g.W)
 t=(np.arange(g.H)-1)*g.step
 a=np.arange(g.W)*g.step
 dw=np.clip((g.rim(a)[None,:]-t[:,None])/10,0,1)
 adj=(np.clip(coarse,-1.1,1.1)*dw).ravel()
 g.R+=adj
 e=y-design@adj
 print('radial change pct',np.quantile(adj,[0,.05,.5,.95,1]).round(3))
 stats=[]
 for group in sorted(set(groups)):
  s=(groups==group)&test
  if not s.any():continue
  row=[int(group),int(sum(s)),*np.percentile(abs(y[s]),[50,95]),*np.percentile(abs(e[s]),[50,95])]
  print('test equiv mm',np.round(row,3));stats.append(row)
 np.savetxt(p/'prediction.csv',stats,fmt='%.5f',delimiter=',',header='group,points,old_p50_mm,old_p95_mm,predicted_p50_mm,predicted_p95_mm',comments='')
 np.save(p/'update.npy',adj)
 g.save(p/'model.npz')
if __name__=='__main__':
 os.environ['HOLES']=sys.argv[3]
 refine(*sys.argv[1:])
