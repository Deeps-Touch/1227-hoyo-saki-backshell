from hull import *
import scipy.sparse as sp
from scipy.sparse.linalg import spsolve
from scipy.ndimage import gaussian_filter1d
from scipy.interpolate import CubicSpline
def basis(x):
 i=np.floor(x).astype(int);w=x-i;v=1-w
 return np.stack([v**3,4-6*w*w+3*w**3,4-6*v*v+3*v**3,w**3],axis=-1)/6, i[:,None]+np.arange(-1,3)
class Skin:
 def __init__(self,step=4,R=None,edge=None):
  self.step=step;self.W=int(360/step);self.H=int(144/step)+4;self.L=self.W*self.H;self.R=R;self.edge=edge
 def design(self,t,a):
  T,A=np.broadcast_arrays(t,a);q=T.flatten()/self.step+1
  b,j=basis(q);d,k=basis(A.flatten()/self.step)
  indices=(j[:,:,None].clip(0,self.H-1)*self.W+k[:,None,:]%self.W).reshape(-1,16)
  return sp.csr_matrix(((b[:,:,None]*d[:,None,:]).ravel(),indices.ravel(),np.arange(0,(len(q)+1)*16,16)),shape=(len(q),self.L))
 def radial(self,t,a):
  T,A=np.broadcast_arrays(t,a)
  if T.size>240000:
   v=[self.radial(x,y) for x,y in zip(np.array_split(T.ravel(),(T.size+219999)//220000),np.array_split(A.ravel(),(T.size+219999)//220000))]
   return np.concatenate(v).reshape(T.shape)
  return (self.design(t,a)@self.R).reshape(T.shape)
 def point(self,t,a):return O+axis(t,a)*self.radial(t,a)[...,None]
 def normal(self,t,a):
  t=np.maximum(.05,t);u=self.point(t+.02,a)-self.point(t-.02,a);v=self.point(t,a+.02)-self.point(t,a-.02)
  n=np.cross(v,u);return n/np.linalg.norm(n,axis=-1,keepdims=True)
 def penalty(self):
  W=self.W;H=self.H
  G=sp.eye(self.L,format='csr')
  I=np.arange(self.L).reshape(H,W);im=np.roll(I,1,axis=1).ravel();ip=np.roll(I,-1,axis=1).ravel()
  T=np.repeat(np.maximum(.14,np.sin(np.deg2rad((np.arange(H)-1)*self.step))),W)
  h=G[ip]+G[im]-2*G;v=G[:-2*W]+G[2*W:]-2*G[W:-W]
  j=G[ip]-G;j=j[W:]-j[:-W]
  cap=sp.csr_matrix(self.design(np.zeros(W),np.arange(W)*self.step))
  h1=(cap-cap[np.zeros(W,dtype=int)])*40.
  return sp.vstack([h.multiply((1/T**1.5)[:,None]),v,j.multiply((1.414/T[W:])[:,None]),h1],format='csr')
 def save(self,path):np.savez(path,step=self.step,R=self.R,edge=self.edge,origin=O)
 @staticmethod
 def load(path='fine/skin.npz'):
  x=np.load(path);return Skin(float(x['step']),x['R'],x['edge'])
 def rim(self,a):
  v=self.edge
  return CubicSpline(np.linspace(0,360,len(v)+1),np.r_[v,v[0]],bc_type='periodic')(a%360)
def controls(where):
 rings=read_csv('vents/A_validated_rings.csv')
 vents=json.load(open(os.environ.get('HOLES','vents/A_cad.json')))
 locks=json.load(open('detail/local/pose.json'))
 samples=[];subsets={}
 def group(name,X,w=15,offset=0):
  T,A,R=sph(X)
  subsets[name]=(T,A,R)
  samples.append(np.c_[T,A,R+offset,np.broadcast_to(w,T.shape),np.full(T.shape,1.)])
 valid=(rings['good']>=5)&(rings['median_px']<1.8)
 group('outer',xyz(rings[valid&(rings['side']=='outside')]),15,-.13)
 group('inner',xyz(rings[valid&(rings['side']=='inside')]),2,4.45)
 group('vents',np.array([v['center'] for v in vents])+np.array([v['n'] for v in vents])*1.75,np.array([10 if v.get('grade')=='dual' else .8 for v in vents]))
 for name,q in locks.items():
  x,y=np.meshgrid([-11.,0,11],[-6.,0,7.,13.]);X=np.stack((x.ravel(),y.ravel(),np.zeros(x.size)),1)@np.array(q['xyz_columns']).T+q['origin'];group('lock'+name,X,32)
 return np.vstack(samples),subsets
def solve(where='fine',step=4):
 x=np.load(where+'/hull.npz');t,a,h=x['t'],x['a'],x['r'].astype(float)
 T,A=np.meshgrid(t,a,indexing='ij')
 g=Skin(step);Ctr,subsets=controls(where)
 r=median_filter(h[5],size=(1,3),mode=('nearest','wrap')) if False else h[5]
 # Order statistic chosen to reject undersegmentation and dark occluders
 r=r-.23;temp=gaussian_filter(r,(1.2,1),mode=('nearest','wrap'))
 slope=np.gradient(temp,t,axis=0);i=np.argmax((slope<-1.4)&(T>92),axis=0)
 end=t[i];end[end<92]=125
 end=median_filter(end,7,mode='wrap')
 keep=(T<end[None,:]-.85)&(r>97)&(r<163)
 W=np.clip(1/(1+np.square((h[-1]-h[3])/2)),.16,1)*np.maximum(.05,np.sin(np.deg2rad(T)))**1.35
 W[T<25]*=.11
 data=np.vstack([np.c_[T[keep],A[keep],r[keep],W[keep]*t[1]*a[1],np.zeros(np.sum(keep))],Ctr])
 d=g.design(data[:,0],data[:,1]);P=g.penalty()
 reg=P.T@P*(2.8*(4/step)**2)
 b=data[:,2];w=data[:,3];support=data[:,4]
 weights=w
 for i in range(8):
  M=d.T@sp.diags(weights)
  g.R=spsolve((M@d+reg).tocsc(),M@b)
  e=d@g.R-b
  weights=w/np.sqrt(1+(e/(.45+support*.25))**2)
  weights[(support==0)&(abs(e)>1.2)]*=.13
  if i in [0,7]:print('fit',i,np.round(np.quantile(abs(e),[.5,.9,.95,.99]),3))
 g.edge=end
 for n,(tt,aa,rr) in subsets.items():
  delta=g.radial(tt,aa)-rr;dd=(g.normal(tt,aa)*axis(tt,aa)).sum(1)*delta
  print(n,len(rr),'normal',np.quantile(dd,[0,.1,.5,.9,1]).round(2))
  if n=='inner':np.savetxt(where+'/inner.csv',np.c_[tt,aa,dd],fmt='%.3f',delimiter=',')
 return g
def refine_rim(g,C,where):
 # At each angle constrain the top edge with a bundle of rays from the far side.
 with cf.ThreadPoolExecutor(6) as p:P=list(p.map(profile,C.items()))
 a=np.arange(0,360,.25);t=g.rim(a);t0=t.copy()
 for it in range(14):
  r=g.radial(t,a)
  d=limits(P,axis(t,a))-r
  q=np.partition(d,6,axis=0)
  e=(q[3]+q[4]+q[5])/3
  if it in [0,13]:print('edge',it,np.round(np.quantile(e,[.01,.1,.5,.9,.99]),2))
  t=t+np.clip(.55*(e+.19),-1.8,1.5)
  t=gaussian_filter1d(median_filter(t,size=3,mode='wrap'),.92,mode='wrap')
  t=np.clip(t,t0-5,t0+4.0)
 g.edge=t
 Q=g.point(t,a);print('rim XYZ bounds',Q.min(0).round(2),Q.max(0).round(2))
 np.savetxt(where+'/edge.csv',np.c_[a,t0,t,Q],fmt='%.4f',delimiter=',')
 return g
def check(g,C,where):
 imgs=[]
 for k in ['214/0025','214/0050','214/0012','215/0013','215/0034','217/0015','217/0031','217/0001']:
  c=C[k];img=cv.imread('source/'+k+'.jpg');a=np.arange(0.,360,.25);t=g.rim(a)
  X=g.point(t,a)
  uv=project(X,c);cv.polylines(img,[uv.round().astype(np.int32)],True,(80,255,80),2,cv.LINE_AA)
  for z in [0.,90.,65.,40.]:
   line=project(g.point(np.full(len(a),z),a),c);cv.polylines(img,[line.round().astype(np.int32)],True,(220,140,75),1,cv.LINE_AA)
  x,y=project([O],c)[0].round().astype(int)
  r=int(c[0][0,0]*165/np.linalg.norm(center(c)-O))
  roi=img[y-r:y+r,x-r:x+r]
  imgs.append(cv.resize(roi,(375,375),interpolation=cv.INTER_AREA))
 cv.imwrite(where+'/rim.jpg',np.vstack([np.hstack(imgs[:4]),np.hstack(imgs[4:])]))
if __name__=='__main__':
 where=sys.argv[1] if len(sys.argv)>1 else 'fine'
 C=camdata(os.environ.get('CAMS','pose/cameras.json'))
 g=solve(where)
 g=refine_rim(g,C,where);g.save(where+'/skin.npz')
 check(g,C,where)
