"""Rigid registration from independent hand-mark tracks. Never rescale a calibrated millimetre frame."""
from triangulate import *
from inspecttracks import select
from scipy.spatial.distance import pdist
def rigid(A,B):
 # row convention: A@R.T+t is fitted to B
 a=np.mean(A,0);b=np.mean(B,0)
 U,S,V=np.linalg.svd((A-a).T@(B-b))
 R=V.T@U.T
 if np.linalg.det(R)<0:V[-1]*=-1;R=V.T@U.T
 return R,b-R@a
def triangles(X):
 indices=np.array(list(combinations(range(len(X)),3)),int)
 if len(indices)==0:raise ValueError('Need three non-collinear common markers')
 P=X[indices]
 L=np.linalg.norm(P[:,[1,2,0]]-P[:,[2,0,1]],axis=-1)
 # Order by opposite edge length so point correspondences are invariant to permutations.
 order=np.argsort(L,axis=1)
 I=np.take_along_axis(indices,order,axis=1)
 S=np.take_along_axis(L,order,axis=1)
 valid=(S[:,0]>22)&(S[:,2]>90)&(S[:,0]+S[:,1]>S[:,2]+18)&(np.min(np.diff(S,axis=1),axis=1)>3)
 return I[valid],S[valid]
def register(X,Y,tol=.9):
 '''Align observed B markers X to reference A markers Y. Return rigid transform and mutually unique inliers.'''
 src_i,src_s=triangles(X); ref_i,ref_s=triangles(Y)
 tree=cKDTree(ref_s);target=cKDTree(Y)
 ids=tree.query_ball_point(src_s,r=tol*2.1)
 choices=[(i,j) for i,L in enumerate(ids) for j in L]
 if not choices:raise ValueError('No similar triangles')
 if len(choices)>5000:
  rng=np.random.default_rng(1227); choices=[choices[i] for i in rng.choice(len(choices),5000,replace=False)]
 best=None;score=0
 for i,j in choices:
  R,t=rigid(X[src_i[i]],Y[ref_i[j]])
  err,_=target.query(X@R.T+t,distance_upper_bound=tol*2.)
  q=np.sum(np.maximum(0.,1-(err/(tol*2))**2))
  if q>score:best=(R,t);score=q
 if best is None:raise ValueError('No rigid transform')
 R,t=best
 for k in range(5):
  D=cdist(X@R.T+t,Y)
  j=np.argmin(D,axis=1)
  good=np.flatnonzero((D[np.arange(len(X)),j]<tol*(2 if k==0 else 1.55)) & (np.argmin(D,axis=0)[j]==np.arange(len(X))))
  if len(good)<5:raise ValueError('Fewer than 5 mutually matching markers')
  R,t=rigid(X[good],Y[j[good]])
 d=np.linalg.norm(X[good]@R.T+t-Y[j[good]],axis=1)
 return R,t,good,j[good],d
def registration(src,kind='rings',tol=.9):
 b=json.loads((home/(src+'_tracks.json')).read_text())[kind]
 a=json.loads((home/'A_validated.json').read_text())[kind] if kind=='rings' else json.loads((home/'A69_cad.json').read_text())
 B=[i for i in select(b,kind) if b[i]['high']>=5 and b[i]['median_px']<(1.8 if kind=='rings' else 4.)]
 A=[i for i,s in enumerate(a) if (kind!='rings' or (s['high']>=5 and s['median_px']<1.8))]
 X=np.array([b[i]['center'] for i in B])
 Y=np.array([a[i]['center'] for i in A])
 R,t,I,J,d=register(X,Y,tol)
 print(src,kind,'inliers',len(I),'of',len(B),len(A),'error quantiles',np.round(np.percentile(d,[0,25,50,75,90,100]),3),'R',np.round(R,4),'t',np.round(t,3))
 matches=[dict(src_id=int(B[i]),dst_id=int(a[A[j]]['id']),d_mm=round(float(err),4)) for i,j,err in zip(I,J,d)]
 result=dict(src=src,target='A',kind=kind,R=R.tolist(),t=t.tolist(),convention='X_A = R @ X_src + t',scale=1.,matches=matches)
 (home/(src+'_to_A_'+kind+'.json')).write_text(json.dumps(result))
 return result
if __name__=='__main__':
 for src in sys.argv[1:]:
  for kind in ['rings','vents']:
   try:registration(src,kind,.9 if kind=='rings' else 2.1)
   except ValueError as e:print(src,kind,e)
