from build24 import *
import igl.copyleft.cgal as cgal
B=np.dtype([('normal','<f4',3),('v','<f4',(3,3)),('attr','<u2')])
q={}
for k in ('26','24','25'):
 for mode in ('scale','blank','circle','fixed'):
  name='web'+k+'-'+mode
  path=D/'qa'/(name+'.stl')
  tri=np.fromfile(path,dtype=B,offset=84)['v']
  V,I=np.unique(tri.reshape(-1,3),axis=0,return_inverse=True)
  V=V.astype('d');F=I.reshape(-1,3).astype('int64')
  n=np.sum(np.min(np.abs(F-np.roll(F,1,axis=1)),axis=1)==0)
  e=(len(F)//2+2-len(V))//2
  a=cgal.remesh_self_intersections(V,F,detect_only=True,first_only=False,cutoff=300)[2]
  q[name]=dict(merged=int(n),pairs=len(a),handles=e)
  print(name,q[name],flush=True)
  write(D/'qa'/'quantized.json',q)
