"""Check actual STL precision before accepting a boolean result."""
from fittings import *
sys.path.insert(0,str(Path('validation/libs').resolve()))
import igl.copyleft.cgal as cgal
def float_review(m):
 q=m.to_mesh64();V=q.vert_properties[:,:3].astype(np.float32).astype(np.float64);F=np.ascontiguousarray(q.tri_verts,dtype=np.int64)
 pairs=cgal.remesh_self_intersections(V,F,detect_only=True,first_only=False,cutoff=300)[2]
 return len(pairs),V,F
def finish(obj,vrb=True):
 assert obj.num_tri()>0
 M=obj.with_precision(0).remove_degenerates()
 for i,(m,tol) in enumerate([(M,.006),(M,.009),(obj,.006),(M,.004),(obj,.009),(M,.003),(M,0),(obj,.003),(M,.014),(M,.018)]):
  out=m.simplify(tol) if tol else m
  n,V,F=float_review(out)
  if vrb:print('recheck',i,'local tolerance',tol,len(F),'CGAL',n,flush=True)
  if n==0:
   model=tm.Trimesh(V,F,process=False)
   if model.is_volume and len(out.decompose())==1 and out.genus()==obj.genus() and len(np.unique(V,axis=0))==len(V):
    return model,dict(choice=i,faces=len(F),tolerance=tol,handles=obj.genus(),volume_change_mm3=float(model.volume-obj.volume()),single_component=True,cgal_pairs=n)
 raise RuntimeError('No geometric pass after STL quantization')
if __name__=='__main__':
 g,th,obj=construct()
 m,info=finish(obj-fasteners())
 print(info);m.export('draft/pass.stl')
