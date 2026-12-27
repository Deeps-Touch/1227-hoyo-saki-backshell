from geo import *
from scipy.ndimage import median_filter,gaussian_filter,uniform_filter1d
from scipy.interpolate import CubicSpline
import concurrent.futures as cf
cv.setNumThreads(1)
O=np.array([-3.5,3.8,204.])
def sph(X):
 x,y,z=(X-O).T;r=np.sqrt(x*x+y*y+z*z)
 return np.degrees(np.arccos(-z/r)),np.degrees(np.arctan2(y,x))%360,r
def axis(t,a):
 t=np.radians(t);a=np.radians(a)
 return np.stack(np.broadcast_arrays(np.sin(t)*np.cos(a),np.sin(t)*np.sin(a),-np.cos(t)),axis=-1)
def contour(k):
 if os.environ.get('POLISHED') and Path('polish',k+'.npy').exists():return np.load(Path('polish',k+'.npy'))
 p=Path('outline',k+'.npy');p.parent.mkdir(parents=True,exist_ok=True)
 src=Path('mask',k+'.png')
 if p.exists() and p.stat().st_mtime>src.stat().st_mtime:return np.load(p)
 mask=cv.imread(str(src),0)
 chains,_=cv.findContours(mask,cv.RETR_EXTERNAL,cv.CHAIN_APPROX_NONE)
 poly=max(chains,key=cv.contourArea).reshape(-1,2).astype(float)
 np.save(p,poly)
 return poly
def profile(kc):
 k,c=kc;K,d,R,t=c
 p=contour(k)
 m=R@O+t;uv=cv.undistortPoints(p.reshape(-1,1,2),K,d).reshape(-1,2)-m[:2]/m[2]
 x,y=uv.T;theta=np.arctan2(y,x);D=np.sqrt(x*x+y*y)
 # Order by polar direction. Keep the outer envelope for non star-convex rims.
 h=8192;rr=np.full(h,-1.)
 ii=np.rint(theta*(h/np.pi/2)).astype(int)%h
 np.maximum.at(rr,ii,D)
 j=np.where(rr>0)[0]
 rr=np.interp(np.arange(h),j,rr[j],period=h)
 return m,R,uniform_filter1d(rr,3,mode='wrap')
def limits(P,V):
 vals=[]
 for m,R,p in P:
  q=V@R.T
  x,y,z=q.T;x=x-z*(m[0]/m[2]);y=y-z*(m[1]/m[2])
  a=np.arctan2(y,x)*(len(p)/np.pi/2)
  j=np.floor(a).astype(np.int32);w=a-j
  r=(1-w)*p[j]+w*p[j+1]
  den=np.maximum(np.sqrt(x*x+y*y)-r*z,.01)
  vals.append(((m[2]*r)/den).astype('float32'))
 return np.array(vals)
def grid(C,step=1,where='curve'):
 with cf.ThreadPoolExecutor(6) as pool:
  P=list(pool.map(profile,C.items()))
 t=np.arange(0.,140,step);a=np.arange(0.,360,step)
 V=axis(t[:,None],a[None]).reshape(-1,3)
 A=[]
 for part in np.array_split(V,len(V)//15000+1):
  d=limits(P,part);d.partition([0,1,2,3,5,8,11],axis=0)
  A.append(d[[0,1,2,3,5,8,11]])
 labels=np.hstack(A).reshape(-1,len(t),len(a))
 np.savez(where+'/hull.npz',t=t,a=a,r=labels)
 return t,a,labels
def read_csv(path,skip=1):
 return np.genfromtxt(path,delimiter=',',names=True,dtype=None,encoding='utf8')
def xyz(M):return np.c_[M['x'],M['y'],M['z']]
def colorplot(r,mn,mx,scale=3):
 return cv.resize(cv.applyColorMap(np.clip((r-mn)*255/(mx-mn),0,255).astype('uint8'),cv.COLORMAP_TURBO),None,fx=scale,fy=scale,interpolation=cv.INTER_LINEAR)[::-1].copy()
def compare(t,a,rs,where):
 r=rs[2]
 dr=rs[3]-rs[0]
 im=colorplot(r,90,160)
 dev=colorplot(dr,0,4)
 for name in ['rings','vents','screws']:
  data=read_csv('vents/A_validated_'+name+'.csv');T,A,R=sph(xyz(data))
  i=np.round(T/t[1]).astype(int);j=np.round(A/a[1]).astype(int)%len(a)
  res=rs[:,i,j]-R[None]
  for side in (['inside','outside'] if name=='rings' else [name]):
   sel=(data['side']==side) if name=='rings' else np.ones(len(R),bool)
   print(side,sel.sum(),np.round(np.quantile(res[:,sel],[.1,.5,.9],axis=1),2))
   for m in np.where(sel)[0]:
    x=round(A[m]/a[1]*3);y=im.shape[0]-round(T[m]/t[1]*3)
    cv.circle(im,(x,y),4,{'inside':(254,254,255),'outside':(0,0,0),'vents':(150,150,150),'screws':(0,30,200)}[side],1)
    cv.putText(dev,str(round(res[2,m],1)),(x,y),0,.35,(230,220,230),1,cv.LINE_AA)
 cv.imwrite(where+'/profile.jpg',np.vstack([im,dev]))
if __name__=='__main__':
 out=sys.argv[1] if len(sys.argv)>1 else 'curve';Path(out).mkdir(exist_ok=True)
 t,a,r=grid(camdata(os.environ.get('CAMS','pose/cameras.json')),float(os.environ.get('STEP','1')),out)
 compare(t,a,r,out)

