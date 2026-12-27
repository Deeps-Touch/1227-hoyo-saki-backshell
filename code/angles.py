from pathlib import Path
import cv2 as cv,numpy as np,sys,csv,collections,json
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation as Rot
def unit(x):return x/np.linalg.norm(x)
def rot(a):return np.array([[np.cos(a),-np.sin(a)],[np.sin(a),np.cos(a)]])
def data(g):
 return [json.loads(p.read_text()) for p in sorted(Path('source',g).glob('*.json'))]
def rect(g):
 rows=data(g);W,H=rows[0]['shape'];fx=rows[0]['lens']*H/35.9;K=np.array([[fx,0,W*.5],[0,fx,H*.5],[0,0,1.]])
 obj=np.array([[-1.,-1,0],[1,-1,0],[1,1,0],[-1,1,0]])*19.1
 L=[];obs=[]
 for i,r in enumerate(rows):
  tags={}
  for key,xy in r['tags'].items():
   xy=np.array(xy)
   ok,w,t=cv.solvePnP(obj,xy,K,None,flags=cv.SOLVEPNP_IPPE)
   if not ok:continue
   n=cv.Rodrigues(w)[0][:,2]
   if n[2]<0:n=-n
   L.append(n)
   tags[key]=xy
  obs.append(tags)
 n=unit(np.median(L,axis=0));u=unit(np.cross([0,1,0],n));v=np.cross(n,u)
 M=np.stack([u,v,n])@np.linalg.inv(K)
 z=[]
 for r in obs:
  qs={}
  for k,xy in r.items():
   a=np.c_[xy,np.ones(4)]@M.T
   qs[k]=a[:,:2]/a[:,2:]
  z.append(qs)
 out=[]
 for i,r in enumerate(z):
  t=z[(i+1)%len(z)]
  com=list(set(r)&set(t))
  if len(com)<2:out.append([len(com),np.nan,np.nan]);continue
  a,b=[np.vstack([x[k] for k in com]) for x in (r,t)]
  a-=a.mean(0);b-=b.mean(0)
  theta=np.arctan2(np.sum(a[:,0]*b[:,1]-a[:,1]*b[:,0]),np.sum(a*b))
  err=np.median(np.linalg.norm(a@rot(theta).T-b,axis=1))/np.median(np.linalg.norm(a,axis=1))
  out.append([len(com),np.degrees(theta),err])
 A=np.array(out);print(g,'n=',len(rows),'angle',np.round(A[:,1],2),'sum %.3f step %.4f +- %.3f tilt %.2f'%(A[:,1].sum(),np.nanmedian(A[:,1]),np.nanstd(A[:,1]),np.rad2deg(np.arcsin(n[2]))),'norm',np.round(n,4))
 return A,n,M,obs
if __name__=='__main__':
 for g in sys.argv[1:]:rect(g)
