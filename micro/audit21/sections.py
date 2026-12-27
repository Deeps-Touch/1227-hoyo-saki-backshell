import numpy as np,json,sys,hashlib
from pathlib import Path
D=Path(__file__).resolve().parent; ROOT=D.parents[1]
def load(k):
 g,part=k.split('/')
 where=(ROOT/g if (ROOT/g/(part+'.stl')).exists() else ROOT/'micro/build'/g)
 raw=(where/(part+'.stl')).read_bytes()
 pts=np.ndarray(((len(raw)-84)//50,3,3),dtype='<f4',buffer=raw,offset=96,strides=(50,12,4))
 datum=json.loads((where/'datum.json').read_text())
 return pts,datum,hashlib.sha256(raw).hexdigest()
def local(pts,H):
 origin=H[:,3];axes=H[:,:3]
 keep=np.all(abs(pts[:,0]-origin)<35,axis=1)
 q=(pts[keep]-origin)@axes
 return q[np.all(np.abs(q.mean(1)-[0,0,-1.75])<[25,23,10],axis=1)]
def section(q,i,x):
 coords=q[:,:,i];sel=(coords.min(1)<=x)&(coords.max(1)>x)
 tris=q[sel]
 high=tris[:,:,i]>x
 if not len(tris):return np.empty((0,2,3))
 a=np.argmax(high==(high.sum(1)==1)[:,None],1)
 r=np.arange(len(tris))
 A=tris[r,a][:,None]
 B=tris[r[:,None],(a[:,None]+[1,2])%3]
 t=(x-A[:,:,i])/(B[:,:,i]-A[:,:,i])
 return A+t[:,:,None]*(B-A)
def cuts(s,i,a):
 h=s[:,:,i]
 o=s[(h.min(1)<=a)&(h.max(1)>a)]
 t=(a-o[:,0,i])/(o[:,1,i]-o[:,0,i])
 return o[:,0]+t[:,None]*(o[:,1]-o[:,0])
def values(s,i,x,j):
 return np.sort(cuts(s,i,x)[:,j])
if __name__=='__main__':
 for model in ['v1/back','v2/back','v1/strip','v2/strip','v3final/back']:
  p,d,h=load(model)
  for j,r in enumerate('AB'):
   H=np.array(d[r]);P=[20.14,20.46][j]
   q=local(p,H);s=section(q,2,-1.749)
   print(model,r,'det',np.linalg.det(H[:,:3]),'n',len(q),'sx',values(s,1,0,0).round(4))
   for x in [-P*.5,0,P*.5]:
    sec=section(q,0,x)
    print(x,'mid',values(s,0,x,1).round(4),'rim',sec[:,:,1].min().round(4),'z4',values(sec,1,4,2).round(4))
