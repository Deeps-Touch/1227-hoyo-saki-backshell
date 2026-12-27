"""Exploratory ranking only. Regular triangle shell proxy from through-thickness rays.
Same exterior reference geometry and all-round supported lip. No seam slip, latches,
material failure, wall/infill anisotropy, as-printed flaws or human loading model.
Run from repository root. Results are not physical predictions."""
from polar import *
from scipy import sparse as sp
from scipy.sparse.linalg import splu
from scipy.spatial import cKDTree
from embreex import rtcore_scene,mesh_construction
import shapely
from pathlib import Path
def norm(x):return np.linalg.norm(x,axis=-1)
def unitv(x):return x/norm(x)[:,None]
def dot(x,y):return np.sum(x*y,axis=-1)
def outer3(x,y):return np.einsum('ij,ik->ijk',x,y)
def grid(h):
 y,x=np.mgrid[-int(298/h):int(298/h)+1,-int(268/h):int(268/h)+1]
 uv=np.stack([(x+.5*(y%2))*h,y*h*3**.5/2],axis=-1)
 o=np.arange(x.size).reshape(x.shape)[:-1,:-1].ravel()
 p=y[:-1,:-1].ravel()%2;w=x.shape[1]
 f=np.vstack([np.c_[o,o+1,o+w+p],np.c_[o+w+1,o+w,o+1-p]])
 uv=uv.reshape(-1,2)
 uv0=uv[f].mean(axis=1)
 f=f[shapely.contains_xy(edge,uv0[:,0],uv0[:,1])]
 t,a=back(uv);X=g.point(t,a);N=g.normal(t,a)
 return uv,X,N,f
def run(ver,h):
 uv,X,N,f=grid(h)
 v=tm.load_mesh(('v3rev' if ver==23 else 'v'+str(ver))+'/photo_frame/back.stl',process=False)
 scene=rtcore_scene.EmbreeScene();geo=mesh_construction.TriangleMesh(scene,np.array(v.vertices,'f'),np.array(v.faces,'i'))
 def width(q):
  t,a=back(q)
  p=g.point(t,a);n=g.normal(t,a)
  d=scene.run(np.array(p+n*2,'f'),np.array(-n,'f'),output=1)['tfar']
  z=scene.run(np.array(p-n*12,'f'),np.array(n,'f'),output=1)['tfar']
  return 14.-d-z
 # Centroid rule on a common grid plus tests at the three inner quadrature points.
 cen=uv[f].mean(1)
 th=width(cen);keep=(th>1.5)&(th<10.)
 for j in range(3):keep &= width(.54*cen+.46*uv[f[:,j]])>1.5
 f=f[keep];th=th[keep]
 # Suppress isolated specks with no joined edge.
 from trimesh.graph import connected_components,face_adjacency
 links=face_adjacency(faces=f)
 cc=max(connected_components(links),key=len)
 f=f[cc];th=th[cc]
 used,f=np.unique(f,return_inverse=True);f=f.reshape(-1,3)
 X=X[used];N=N[used];uv=uv[used]
 A,B,C=X[f].transpose(1,0,2)
 ni=np.cross(B-A,C-A);area=norm(ni)/2;normal=unitv(ni)
 ex=unitv(B-A);ey=np.cross(normal,ex)
 grad=np.cross(normal[:,None],np.stack([C-B,A-C,B-A],1))/(area*2)[:,None,None]
 gx=np.einsum('ijk,ik->ij',grad,ex);gy=np.einsum('ijk,ik->ij',grad,ey)
 strain=np.stack([outer3(gx,ex),outer3(gy,ey),outer3(gx,ey)+outer3(gy,ex)],1).reshape(len(f),3,9)
 nu=.34;mat=np.array([[1,nu,0],[nu,1,0],[0,0,(1-nu)/2]])/(1-nu**2)
 km=(strain.transpose(0,2,1)@mat@strain)*(th*area)[:,None,None]
 def scatter(f,local):
  idx=(3*f[:,:,None]+np.arange(3)).reshape(len(f),-1)
  r,c=np.broadcast_arrays(idx[:,:,None],idx[:,None,:])
  return sp.coo_matrix((local.ravel(),(r.ravel(),c.ravel())),shape=(X.size,X.size)).tocsr()
 K=scatter(f,km)
 # Dihedral derivative per shared edge from the two in-plane co-normals.
 ef=np.concatenate([f[:,[1,2,0]],f[:,[2,0,1]],f])
 ord=np.argsort(ef[:,:2],axis=1)
 ef[:,:2]=np.take_along_axis(ef[:,:2],ord,axis=1)
 key=ef[:,0]*len(X)+ef[:,1];ids=np.argsort(key)
 k=np.flatnonzero(np.diff(key[ids])==0);l=ids[k];r=ids[k+1]
 e=ef[l];E=X[e[:,1]]-X[e[:,0]];le=norm(E)
 def hinge(ii):
  opposite=X[ef[ii,2]]-X[e[:,0]]
  frac=dot(opposite,E)/le**2
  return normal[ii%len(f)]/norm(opposite-frac[:,None]*E)[:,None],frac
 L,a=hinge(l);R,b=hinge(r)
 # Use the same orientation of adjacent face normals.
 q=np.stack([L*(a-1)[:,None]+R*(b-1)[:,None],-L*a[:,None]-R*b[:,None],L,R],1).reshape(-1,12)
 tl=th[l%len(f)];tr=th[r%len(f)]
 dl=tl**3/(12*(1-nu**2));dr=tr**3/(12*(1-nu**2))
 kb=le**2/(area[l%len(f)]/dl+area[r%len(f)]/dr)
 K+=scatter(np.c_[e,ef[r,2]],outer3(q,q)*kb[:,None,None])
 # Perimeter displacement held at zero. Each load spread over a local patch.
 fixed=cKDTree(P).query(uv)[0]<14
 free=np.repeat(~fixed,3)
 forces=[]
 for target in [[0,0],[0,-94],[119,9],[-119,9]]:
  radius=norm(uv-target)
  weight=np.maximum(0.,1.-(radius/24)**2)**2
  w=weight*np.bincount(f.ravel(),np.repeat(area/3,3))
  q=(-N*w[:,None]/w.sum()).ravel()
  forces.append(q[free])
 F=np.array(forces).T
 K=K[free,:][:,free].tocsc()
 solve=splu(K,permc_spec='MMD_AT_PLUS_A',diag_pivot_thresh=0.0)
 U=solve.solve(F)
 energy=np.sum(U*F,axis=0)
 err=norm((K@U-F).T)/norm(F.T)
 result=dict(version=ver,spacing=h,triangles=len(f),coverage_cm3=round(float(area@th)/1000,3),free=len(U),max_relative_residual=float(err.max()),relative_units_compliance=energy.tolist())
 print(result,flush=True)
 assert err.max()<1e-6 and min(energy)>0
 return result
if __name__=='__main__':
 out=Path('micro/wing25/screen.json')
 allruns=[]
 for h in [3.6,2.65,2.05]:
  runs=[run(v,h) for v in (23,24,25)]
  for r in runs:r['relative_displacement']=(np.array(r['relative_units_compliance'])/runs[0]['relative_units_compliance']).round(3).tolist()
  allruns.extend(runs);out.write_text(json.dumps(allruns,indent=2))
