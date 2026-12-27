"""Validate a small SE(3) refinement from silhouette gradients; never scale the object or the board."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
from surface import *
from scipy.spatial.transform import Rotation
from scipy.optimize import least_squares
def check(name,samples,aligned,ref,original,dst):
 data=np.load(Path(samples)/(name+'.npy'));X,J,d,s,b=data[:,:3],data[:,3:6],data[:,6],data[:,7],data[:,8].astype(int)
 g=Skin.load('tips/model.npz')
 u=Skin.load(Path(ref)/'model.npz')
 t,a,r=sph(X);dr=u.radial(t,a)-g.radial(t,a)
 y=d*s-s*np.einsum('ij,ij->i',J,axis(t,a))*dr
 sel=(g.rim(a)-t>3)&(abs(g.radial(t,a)-r)<.6)&(abs(y)<3.)
 A=s[:,None]*np.hstack([J,np.cross(X-O,J)/125.])
 M=sel&(b%4!=0);H=sel&(b%4==0)
 v=least_squares(lambda v:np.r_[A[M]@v-y[M],v*3],np.zeros(6),loss='soft_l1',f_scale=.28).x
 v*=float(os.environ.get('FRACTION','1'));Q=Rotation.from_rotvec(v[3:]/125).as_matrix();T=O+v[:3]-Q@O
 print(name,'delta',v.round(4),'img plane pct50/95',np.quantile(abs(y[H]),[.5,.95]).round(3),np.quantile(abs((y-A@v)[H]),[.5,.95]).round(3))
 base=json.load(open(original));U=np.array(base['R']);L=np.array(base['t'])
 old=json.load(open(Path(aligned)/'cameras.json'))
 pts=read_csv('vents/A_validated_rings.csv');X0=xyz(pts[(pts['good']>=5)&(pts['median_px']<1.8)&(pts['side']=='outside')])
 from scipy.spatial import cKDTree
 from collections import defaultdict
 cds=defaultdict(list)
 new={}
 for k,c in camdata(Path(aligned)/'cameras.json').items():
  if k[:3]!=name:continue
  ob=json.load(open('vents/obs/'+k+'.json'));K,h,R,t=c
  for field,Q0 in [('rings',X0),('vents',np.array([q['center'] for q in json.load(open('vents/A69_cad.json'))]))]:
   points=np.array([o['p'] for o in ob[field]])
   if not points.size:continue
   o=cKDTree(points)
   for j in [0,1]:
    P=project(Q0 if not j else Q0@Q.T+T,c)
    dd=o.query(P)[0];cds[(field,j)].extend(dd[dd<6])
  new[k]=dict(old[k],R=(R@Q).tolist(),t=(t+R@T).tolist())
 for label,vv in cds.items():print(label,len(vv),np.percentile(vv,[50,90]).round(2))
 if dst:
  dst=Path(dst);dst.mkdir(exist_ok=True)
  (dst/(name+'.json')).write_text(json.dumps(dict(R=(Q.T@U).tolist(),t=(Q.T@(L-T)).tolist(),method='object edge refinement',correction_mm=v.tolist(),convention='X_A = R @ X_B + t'),indent=1))
  (dst/('aligned'+name+'.json')).write_text(json.dumps(new))
if __name__=='__main__':check(*sys.argv[1:])

