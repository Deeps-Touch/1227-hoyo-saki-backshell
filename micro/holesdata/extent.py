from sections import *
from embreex.rtcore_scene import EmbreeScene
from embreex.mesh_construction import TriangleMesh
def ranges(q,step=.05):
 x,y=np.meshgrid(np.arange(-19,19+.5*step,step),np.arange(-10,13+.5*step,step))
 S=EmbreeScene();M=TriangleMesh(S,np.ascontiguousarray(q.reshape(-1,3),'f4'),np.arange(q.size//3,dtype='i').reshape(-1,3))
 def face(sign):
  a=np.stack([x.ravel(),y.ravel(),np.full(x.size,10*sign)],axis=1).astype('f')
  b=np.zeros_like(a);b[:,2]=-sign
  hit=S.run(a,b,output=True)
  z=(10-hit['tfar'])*sign;z[hit['primID']<0]=np.nan
  return z.reshape(x.shape)
 A=face(1);B=face(-1)
 return x,y,A,B
if __name__=='__main__':
 for k in ['v1/solid','v2/solid','v2/mark']:
  p,d,_=load(k)
  for r in ['A','B']:
   x,y,a,b=ranges(local(p,np.array(d[r])))
   err=np.maximum(np.abs(a),np.abs(b+3.498))
   print(k,r)
   for j in [-6,-5,-4,0,3,5,6,7]:
    row=int(np.argmin(abs(y[:,0]-j)))
    m=err[row];xi=x[row]
    sx=np.where(m<.025)[0];g=np.split(sx,np.where(np.diff(sx)>1)[0]+1)
    g=max(g,key=len)
    print(j,np.round([xi[g.min()],xi[g.max()]],2), np.round(np.quantile(m[(abs(xi)<14.01)],[.5,.99,1]),5))
