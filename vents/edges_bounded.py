"""Multi-view 3D vent fitting through near-side aperture edge registration."""
from aperture import *
from scipy.spatial.transform import Rotation
from scipy.ndimage import map_coordinates
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor

def prepare(cams,profiles):
 byview=defaultdict(list)
 for i,p,L,E in profiles:
  for e in E:
   if e['sq']>.028 and abs(e['a'])>.5:
    byview[e['key']].append((i,e['a'],p))
 def extract(key):
  cam=Camera(key,cams[key])
  image=cv.imread(str(home.parent/'source'/(key+'.jpg')),cv.IMREAD_GRAYSCALE)
  views=[]
  for i,a,p in byview[key]:
   uv=cam.project(p)[0]
   x,y=np.rint(uv).astype(int)
   z=image[y-70:y+71,x-70:x+71]
   if z.shape!=(141,141): continue
   views.append((i,key,a,z))
  return views
 out=defaultdict(list)
 with ThreadPoolExecutor(3) as pool:
  for views in pool.map(extract,sorted(byview)):
   for i,key,a,z in views:out[i].append((key,a,z))
 root=home/'cache'
 root.mkdir(exist_ok=True)
 for i,rows in out.items():
  np.savez(root/('%03d.npz'%i),keys=[a[0] for a in rows],cos=[a[1] for a in rows],gray=[a[2] for a in rows])
 print('Prepared',sum(map(len,out.values())),'observations',flush=True)
def fitone(cameras,item,template,show=False):
 i,p,L,E=item
 data=np.load(home/'cache'/('%03d.npz'%i));keys=data['keys']
 cams=[cameras[k] for k in keys]
 cos=data['cos']
 imgs=data['gray']
 # Projection model linearized at the original position. Keep the second-order homogeneous division term.
 A=np.array([c.project(np.vstack((p,p+np.eye(3),p-np.eye(3)))) for c in cams])
 b=A[:,0]-np.round(A[:,0])+70
 jac=(A[:,1:4]-A[:,4:])*.5
 depth=np.array([c.R[2]@p+c.t[2] for c in cams])
 Zp=np.array([c.R[2] for c in cams])/depth[:,None]
 s=np.sign(cos)
 G=np.stack([cv.GaussianBlur(im,(5,5),.76) for im in imgs])
 gx=np.stack([cv.Sobel(im,cv.CV_32F,1,0,ksize=3,scale=.125) for im in G])
 gy=np.stack([cv.Sobel(im,cv.CV_32F,0,1,ksize=3,scale=.125) for im in G])
 base=np.c_[template[::4],np.zeros(len(template[::4]))]
 zshape=-np.sum(base[:,:2]**2,axis=1)/280.
 def geom(x):
  center=x[:3]@L
  frame=Rotation.from_rotvec(x[3:6]).as_matrix()@L
  shell=3.5+x[8]
  contour=base.copy()
  contour[:,:2]*=np.exp(x[6:8])
  contour[:,2]=zshape
  d=(contour@frame+center)[None,:,:]+s[:,None,None]*shell*.5*frame[2]
  proj=b[:,None,:]+np.einsum('ijd,idk->ijk',d,jac)/(1+np.einsum('ijd,id->ij',d,Zp))[:,:,None]
  return proj,center,frame,shell
 def get_edges(uv,window,sigma):
  tangent=unit(np.roll(uv,-1,axis=1)-np.roll(uv,1,axis=1))
  norm=tangent[:,:,[1,0]]*[1,-1]
  norm*=np.sign(np.mean(np.sum(norm*(uv-uv.mean(1,keepdims=True)),axis=-1),axis=1))[:,None,None]
  d=np.arange(-window,window+.5,.5)
  pts=uv[:,:,None,:]+norm[:,:,None,:]*d[:,None]
  px=pts[:,:,:,0].reshape((len(uv),-1));py=pts[:,:,:,1].reshape((len(uv),-1))
  U=px.astype(np.float32);V=(py+np.arange(len(uv))[:,None]*141).astype(np.float32)
  ix=cv.remap(gx.reshape(-1,141),U,V,cv.INTER_LINEAR).reshape(pts.shape[:-1])
  iy=cv.remap(gy.reshape(-1,141),U,V,cv.INTER_LINEAR).reshape(pts.shape[:-1])
  dx=np.abs(ix*norm[:,:,None,0]+iy*norm[:,:,None,1])
  dross=np.abs(-iy*norm[:,:,None,0]+ix*norm[:,:,None,1])
  mag=dx/(.95+dross/(dx+.1))
  # Prefer first plausible rim from outside. Saturate strong gradients to reduce preference for far edges.
  Q=(mag/(mag+4))**1.4
  z=Q*np.exp(-.5*((d-.3)/sigma)**2)
  k=np.argmax(z,axis=-1)
  k=np.clip(k,1,len(d)-2)
  n,m=np.indices(k.shape)
  left=dx[n,m,k-1];middle=dx[n,m,k];right=dx[n,m,k+1]
  delta=np.clip(.5*(right-left)/(np.maximum(2*middle-left-right,.1)),-.9,.9)
  t=d[k]+delta*.5
  weight=Q[n,m,k]*(.8+.2*np.abs(cos[:,None]))
  weight*=np.clip((middle-1.8)/3.,0.,1.)
  weight*=np.clip((2*middle-left-right)/(middle+.001)*12,0,1)
  return norm,t,weight
 x=np.zeros(9)
 # weak prior on shell thickness and local orientation, mild anisotropy allowed
 wprior=np.array([1/1.7,1/1.7,1/1.9,1/.125,1/.125,1/.15,1/.026,1/.026,1/.24])
 for it in range(17):
  u,c,frame,h=geom(x)
  win=9 if it<4 else (6 if it<10 else 3.5)
  sig=5 if it<4 else (3.8 if it<10 else 2.4)
  norm,t,weight=get_edges(u,win,sig)
  J=np.stack([(geom(x+v*.0001)[0]-u)/.0001 for v in np.eye(len(x))],axis=-1)
  J=np.einsum('ijk,ijkd->ijd',norm,J)
  w=weight/(1+(t/(sig*.62))**2)
  # Balance inward and outward observations.
  for side in [True,False]:
   ids=(cos>0)==side
   if np.any(ids):w[ids]*=min(1.,650./w[ids].sum())
  H=np.einsum('ijd,ij,ijk->dk',J,w,J);rhs=np.einsum('ijd,ij,ij->d',J,w,t)
  diag=(wprior*1.5)**2
  dx=np.linalg.solve(H+np.diag(diag),rhs-diag*x)
  x+=dx; x[6:8]=np.clip(x[6:8],-.045,.065); x[8]=np.clip(x[8],-1.05 if it>8 else -.15,.90)
  if show:print(i,it,np.round(x,4),round(np.median(np.abs(t[weight>.38])),3),round(w.sum(),1))
 u,c,frame,h=geom(x)
 nrm,d,w=get_edges(u,4,3.)
 projected=base[:,:2]*np.exp(x[6:8])
 rows=[]
 for side in [-1,1]:
  take=(s==side)
  keep=take[:,None]&(w>.3)
  rows.append(dict(side='outside' if side>0 else 'inside',views=int(take.sum()),n=int(keep.sum()),median_px=float(np.median(np.abs(d[keep]))) if keep.any() else None))
 return dict(id=i,initial=p.tolist(),center=(p+c).tolist(),u=frame[0].tolist(),v=frame[1].tolist(),n=frame[2].tolist(),thickness=h,ratios=np.exp(x[6:8]).tolist(),dimensions=np.ptp(projected,axis=0).tolist(),stats=rows,sources=keys.tolist(),support=int((w>.3).sum()),residual=float(np.median(np.abs(d[w>.3]))))
def run(test=[]):
 cams=json.loads((home.parent/'pose'/'cameras.json').read_text())
 profile=fit(cams,None)
 template=np.loadtxt(home/'template_mm.csv',delimiter=',',skiprows=1)
 if not (home/'cache'/'000.npz').exists():prepare(cams,profile)
 cameras={k:Camera(k,v) for k,v in cams.items()}
 results=[]
 for item in profile:
  if test and item[0] not in test:continue
  d=fitone(cameras,item,template,show=len(test)==1)
  print('%2d'%d['id'],'X',np.round(np.subtract(d['center'],d['initial']),2),'ratio',np.round(d['ratios'],3),'t %.3f'%d['thickness'],'views',tuple(z['views'] for z in d['stats']),'err %.2f'%d['residual'],flush=True)
  results.append(d)
 if not test:(home/'A_bounded.json').write_text(json.dumps(results))
if __name__=='__main__':run(list(map(int,sys.argv[1:])))
