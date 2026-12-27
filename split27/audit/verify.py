"""Read-only verification of generated split examples. Usage python -B verify.py 180 [220 256].
Reports only are written under this script's directory. Tests reflect exported float32 geometry.
"""
from pathlib import Path
import os,sys,hashlib,json,math,time,itertools
D=Path(__file__).resolve().parent; ROOT=D.parents[1]
for k in ['OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','OMP_NUM_THREADS']:os.environ[k]='1'
os.environ['TMP']=os.environ['TEMP']=str(D);sys.dont_write_bytecode=True
sys.path[:0]=[str(ROOT/p) for p in ['validation/libs','libs']]
import numpy as np
import igl,igl.copyleft.cgal as cgal
from scipy.spatial import ConvexHull,cKDTree
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from embreex import rtcore_scene,mesh_construction
from collections import Counter
def load(p):return json.loads(Path(p).read_text(encoding='utf-8-sig'))
def sha(p):
 with open(p,'rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def save(p,v):
 p.write_text(json.dumps(v,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf8')
def stat(data):
 x=np.atleast_1d(data).astype('d')
 if not x.size:return {}
 return dict(zip(['min','p01','median','p95','p99','max'],np.percentile(x,[0,1,50,95,99,100]).tolist()),n=int(x.size))
def unit(x):
 x=np.asarray(x,dtype='d')
 return x/np.linalg.norm(x)
def dot(a,b):return np.einsum('...j,...j->...',a,b)
def data(x):return np.ascontiguousarray(x,dtype='d')
def faces(x):return np.ascontiguousarray(x,dtype='int64')
def volume(tri):
 return float(np.sum(dot(tri[:,0],np.cross(tri[:,1],tri[:,2])))/6.)
def cx(P):
 return dict(bounds_mm=[P.min(0).tolist(),P.max(0).tolist()],size_mm=np.ptp(P,axis=0).tolist())
def boxes(p):
 return np.array(list(itertools.product(*p)))
def glom(models):
 o=np.cumsum([0]+[len(m.v) for m in models]);return np.vstack([m.v for m in models]),np.vstack([m.f+k for m,k in zip(models,o)])
class Mesh:
 def __init__(self,p):
  p=Path(p);self.name=p.stem;self.path=p
  raw=np.dtype([('n','<f4',3),('v','<f4',(3,3)),('att','<u2')])
  cnt=int(np.fromfile(p,'<u4',count=1,offset=80)[0]);assert cnt*50+84==p.stat().st_size,p
  pts=np.ascontiguousarray(np.fromfile(p,raw,offset=84)['v']).reshape(-1,3);pts[pts==0]=0.
  assert np.all(np.isfinite(pts)),p
  unique,ids=np.unique(pts.view('V12').ravel(),return_inverse=True)
  self.v=data(unique.view('<f4').reshape(-1,3));self.f=faces(ids.reshape(-1,3))
  self.vol=volume(self.v[self.f])
 def check(self):
  V,F=self.v,self.f
  tri=V[F]
  area=np.linalg.norm(np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0]),axis=1)/2
  n=len(V)
  a=F.ravel();b=F[:,[1,2,0]].ravel()
  edge=np.minimum(a,b)*n+np.maximum(a,b)
  idx=edge.argsort(kind='stable')
  keys=edge[idx];direction=(a<b)[idx].astype(int)
  starts=np.r_[0,np.flatnonzero(np.diff(keys))+1]
  counts=np.diff(np.r_[starts,len(keys)])
  badOrient=np.sum((counts==2)&(np.add.reduceat(direction,starts)!=1))
  comps=connected_components(coo_matrix((np.ones(len(a),'b'),(a,b)),shape=(n,n)),directed=False,return_labels=False)
  badV=int(np.sum(~igl.is_vertex_manifold(F)))
  repeated=int(len(F)-len(np.unique(np.sort(F,axis=1).view('V24').ravel())))
  det=int(np.sum(area==0))
  pairs=cgal.remesh_self_intersections(V,F,detect_only=True,first_only=False,cutoff=300)[2] if det==0 else None
  bad={'boundary_edges':int((counts==1).sum()),'nonmanifold_edges':int((counts>2).sum()),'nonmanifold_vertices':badV,'winding_conflicts':int(badOrient),'duplicates':repeated,'degenerate':det,'cgal_pairs':int(len(pairs)) if pairs is not None else -1}
  euler=n-len(starts)+len(F)
  return dict(sha256=sha(self.path),vertices=n,triangles=len(F),components=int(comps),volume_mm3=self.vol,min_area_mm2=float(area.min()),euler=int(euler),genus=1-euler/2,**cx(V),**bad,ok=bool(comps==1 and self.vol>0 and not any(bad.values())))
class Beam:
 def __init__(self,m):
  self.s=rtcore_scene.EmbreeScene();self.m=mesh_construction.TriangleMesh(self.s,np.asarray(m[0],'f'),np.asarray(m[1],'i'))
 def cast(self,P,N,max_d=50):
  P=np.ascontiguousarray(P,'f');N=np.ascontiguousarray(np.broadcast_to(N,P.shape),'f')
  a=self.s.run(P,N,output=1)
  return np.where((a['primID']>=0)&(a['tfar']<=max_d),a['tfar'],np.inf)
def fit(a,b,spec,bed,margin):
 V=a.v;W=b.v
 accurate=('rotation' in spec and 'translation' in spec)
 if accurate:
  R=np.array(spec['rotation']).reshape(3,3);t=np.array(spec['translation'])
 elif a.f.shape==b.f.shape:
  h=a.v[a.f.ravel()[::37]];w=b.v[b.f.ravel()[::37]]
  if len(h)<12:h=a.v[a.f.ravel()];w=b.v[b.f.ravel()]
  u,z,v=np.linalg.svd((h-h.mean(0)).T@(w-w.mean(0)))
  R=(u@v).T;t=w.mean(0)-R@h.mean(0)
 else:return dict(ok=False,reason='differing triangulation and no placement')
 B=V@R.T+t
 d1=cKDTree(B).query(W)[0];d2=cKDTree(W).query(B)[0];delta=max(float(d1.max()),float(d2.max()))
 det=float(np.linalg.det(R));err=float(np.max(abs(R@R.T-np.eye(3))))
 low=W.min(0);high=W.max(0);size=high-low
 bed=np.array(bed);m=np.array([margin,margin,0.])
 center=bool(np.max(abs((high+low)[:2]))<.002)
 inFrame=bool(np.all(low>=m-.002) and np.all(high<=bed-m+.002) and abs(low[2])<.002)
 fits=bool(np.all(size<=bed-2*m+.002))
 equivalent=bool(abs(det-1.)<.0001 and err<.0001 and delta<.001 and a.f.shape==b.f.shape)
 return dict(given_transform=accurate,det=det,orthogonality_error=err,max_symmetric_vertex_deviation_mm=delta,zero_based_bed_placement_ok=inFrame,centered_xy_frame=center,fits_with_xy_margin=fits,free_mm=(bed-2*m-size).tolist(),height_spare_mm=float(bed[2]-high[2]),body_ok=equivalent,ok=bool(equivalent and fits and (inFrame or (center and abs(low[2])<.002))))
def frame(j):
 n=unit(j['normal'] if 'normal' in j else np.eye(3)[j['axis']])
 u=unit(j['tangent']);u=unit(u-n*np.dot(n,u));v=unit(np.cross(n,u));B=np.stack([u,v,n],1)
 return np.array(j['point']),B
def sweep(j,B):
 a=np.array(j.get('sweep',B[:,2]),dtype='d')
 assert abs(a@B[:,2]-1)<.0001,'Incorrect sweep-normal scale'
 return a
def local_channel(P,j,C,B):
 Q=(P-C)@B
 Q[:,:2]-=Q[:,2:3]*(sweep(j,B)@B[:,:2])
 return Q
def mortise(C,B,j,sgn,beam):
 # A cross grid measuring all blind depths. Probe tangent side walls near the mouth,
 # at mid-depth and immediately before the bottom. Probe solid beyond each wall.
 depth=j['depth'];w=j['width'];h=j['height'];gap=j['gap']
 xf,yf=np.meshgrid(np.linspace(-w*.41,w*.41,7),np.linspace(-h*.4,h*.4,5))
 p=C+xf.reshape(-1,1)*B[:,0]+yf.reshape(-1,1)*B[:,1]
 n=sweep(j,B)*sgn;L=np.linalg.norm(n)
 ds=beam.cast(p+n*.04,n/L,(depth+1)*L)/L+.04
 heights=np.array([.24,depth*.5,depth-.24])[:,None]
 axial=C+heights*n
 x=beam.cast(axial,B[:,0],10.);xx=beam.cast(axial,-B[:,0],10.)
 y=beam.cast(axial,B[:,1],10.);yy=beam.cast(axial,-B[:,1],10.)
 side=np.r_[x-w/2,xx-w/2,y-h/2,yy-h/2]
 missing=int(np.sum(~np.isfinite(ds))+np.sum(~np.isfinite(side)))
 ds=ds[np.isfinite(ds)];side=side[np.isfinite(side)]
 probe=C+np.array([[w/2+gap+.12,0],[-w/2-gap-.12,0],[0,h/2+gap+.12],[0,-h/2-gap-.12]])@B[:,:2].T
 material=beam.cast(probe-n*.3,n/L,L)/L
 return dict(axis_mm_per_normal_mm=float(L),perpendicular_side_clearance_nominal=(gap/np.sqrt(1+(n@B[:,:2])**2)).tolist(),axial=stat(ds),side_clearance_each=stat(side),bottom_allowance_mm=stat(ds-depth+.35),misses=missing,adjacent_solid_samples=int(np.sum(abs(material-.30)<.03)),ok=bool(not missing and abs(side-gap).max()<.035 and abs(ds-depth).max()<.035 and (abs(material-.30)<.03).all()))
def cgal_tests(mesh,positions,triangles):
 # Filter only spatially disjoint triangles. Exact CGAL on the remaining triangles.
 a,b=positions.min(axis=0)-.00001,positions.max(axis=0)+.00001
 flags=np.packbits(np.c_[mesh.v<a,mesh.v>b],axis=1).ravel()
 mask=(np.bitwise_and.reduce(flags[mesh.f],axis=1)==0)
 if not mask.any():return 0
 ids,index=np.unique(mesh.f[mask],return_inverse=True)
 return int(len(cgal.intersect_other(data(mesh.v[ids]),faces(index.reshape(-1,3)),data(positions),faces(triangles),detect_only=True,first_only=False)[0]))
def joint(j,k,pin,meshes,beams,allbeams):
 C,B=frame(j);v=local_channel(pin.v,j,C,B);ext=np.ptp(v,axis=0);center=(v.max(0)+v.min(0))*.5
 w,h,d,g=(float(j[t]) for t in ('width','height','depth','gap'))
 err=np.max(abs(ext-[w,h,2*(d-.35)]))
 area=(w+2*g)*(h+2*g)-2*.23**2
 result=dict(dimensions_mm=ext.tolist(),center_deviation_mm=center.tolist(),target_mm=[w,h,2*(d-.35)],removed_mm3=2*d*area)
 # Independent of which way the normal is labelled. Use centroid side where possible.
 f,t=int(j['from']),int(j['to']);origin=np.array([meshes[a].v.mean(0) for a in [f,t]])
 signs=(-1,1) if (origin[1]-origin[0])@B[:,2]>0 else (1,-1)
 entries=[];contacts=0
 for i,side in zip([f,t],signs):
  q=mortise(C,B,j,side,beams[i]);q.update(part=meshes[i].name,sign=side)
  pinEnd=pin.v-sweep(j,B)*side*(d+.1)
  # Swept convex envelope covers a complete straight insertion from outside
  # one mating face. Parts are separate before final assembly.
  swept=np.vstack([pinEnd,pin.v]);cap=ConvexHull(swept)
  q['insertion_sweep_cgal_pairs']=cgal_tests(meshes[i],swept,cap.simplices)
  entries.append(q)
 for m in meshes:
  lo=m.v.min(0);hi=m.v.max(0)
  if (C>lo-12).all() and (C<hi+12).all():contacts+=cgal_tests(m,pin.v,pin.f)
 result['both_sides']=entries;result['static_cgal_pairs']=contacts
 result['ok']=bool(contacts==0 and err<.03 and abs(center).max()<.03 and all(a['ok'] and not a['insertion_sweep_cgal_pairs'] for a in entries))
 return result

def nearest(srcPts,targets):
 x,y=targets
 tree=igl.AABB();tree.init(x,y)
 out=[]
 for start in range(0,len(srcPts),40000):
  m=tree.squared_distance(x,y,data(srcPts[start:start+40000]))[0]
  out.append(np.sqrt(np.maximum(m,0)))
 return np.concatenate(out)
def unique_planes(joints):
 planes=[]
 for a in joints:
  C,B=frame(a);n=B[:,2];d=C@n
  if all(abs(d-np.dot(n,v)*h)>.0001 or abs(n@v)<.9999999 for v,h in planes):planes.append((n,d))
 return planes
def envelope(s,src,meshes,joints,meta):
 V=src.v*s;F=src.f
 W,G=glom(meshes)
 sourcePts=np.vstack([V,V[F].mean(1)])
 centers=W[G].mean(1)
 groups=np.repeat(np.arange(len(meshes)),[len(m.f) for m in meshes])
 # Identical samples are already a certified upper bound; recompute only unmatched queries.
 def differences(points,mesh,reference):
  dist,ids=cKDTree(reference).query(points,k=1,workers=2)
  need=dist>.00004
  if need.any():dist[need]=nearest(points[need],mesh)
  return dist,ids
 outside=np.vstack([W,centers])
 diff,ids=differences(sourcePts,(W,G),outside)
 labels=np.r_[np.repeat(np.arange(len(meshes)),[len(m.v) for m in meshes]),groups]
 cutmask=np.zeros(len(outside),dtype=bool)
 for n,h in unique_planes(joints):
  cutmask|=abs(outside@n-h)<.002
 for j in joints:
  C,B=frame(j);bounds=[j['width']/2+j['gap']+.003,j['height']/2+j['gap']+.003,j['depth']+.003]
  sel=np.where((abs(outside-C)<10.).all(1))[0]
  cutmask[sel]|=np.all(abs(local_channel(outside[sel],j,C,B))<=bounds,axis=1)
 cand=outside[~cutmask]
 reverse,_=differences(cand,(V,F),sourcePts)
 stats=dict(original_to_assembled_mm=stat(diff),external_to_original_mm=stat(reverse),n_internal_or_seam_excluded_from_reverse=int(cutmask.sum()),ok=bool(diff.max()<.002 and reverse.max()<.002))
 print('Envelope',stats['original_to_assembled_mm'],stats['external_to_original_mm'],flush=True)
 if reverse.max()>=.002:
  stats['reverse_outliers_xyz']=cand[reverse>.002][:4].tolist()
 dt=load(ROOT/'micro/runs/v26/datum.json');M=np.array(dt['world_to_print_rotation_rows']);O=np.array(dt['origin_mm'])
 P=sourcePts[len(V):]/s
 ids=ids[len(V):];d0=diff[len(V):]
 scene=Beam((W,G));prev=Beam((V,F))
 parts={}
 tongue=load(ROOT/'detail/local/tongue_fit.json')
 badge=load(ROOT/'micro/runs/v26/offset.json')['nameplate']
 def mark(name,loc,xyz):
  q=np.all((loc>=xyz[0])&(loc<=xyz[1]),axis=1)
  owners=Counter(meshes[k].name for k in labels[ids[q]])
  parts[name]=dict(face_samples=int(q.sum()),owners=owners,nearest_mm=stat(d0[q]),ok=bool(len(owners)==1 and q.sum()>0 and d0[q].max()<.001))
 mark('tongue',(P@M+O-np.array(tongue['origin_chord_between_shoulders']))@np.array(tongue['axes_as_columns']),[[-26,-6.5,-5.5],[26,18,1.5]])
 mark('engraved_cartouche',(P@M+O-np.array(badge['mean_of_corners_mm']))@np.array(badge['axes_as_columns']),[[-41.,-21.,-11.],[41.,21.,9.]])
 for k in 'AB':
  frame0=np.array(dt[k]);A=frame0[:,:3];T=frame0[:,3]
  mark('seat_'+k,(P-T)@A,[[-17.5,-7.2,-5.5],[17.5,16.5,1.5]])
  pit=20.14 if k=='A' else 20.46
  for sign in [-1,1]:
   name='slot_'+k+('p' if sign>0 else 'm')
   x,y=np.meshgrid(np.arange(-3.,3.01,.04),np.arange(-1.7,1.71,.04))
   p=np.c_[x.ravel()+sign*pit*.5,y.ravel(),np.full(x.size,-8)]
   xyz=(p@A.T+T)*s;n=A[:,2]
   new=scene.cast(xyz,n,16*s);old=prev.cast(xyz,n,16*s)
   delta=np.count_nonzero(np.isfinite(new)!=np.isfinite(old))
   core=np.hypot(np.maximum(abs(x.ravel())-1.4,0),y.ravel())<1.2
   blocked=np.isfinite(new[core]).sum()
   parts[name]=dict(samples=len(new),through=int(np.sum(~np.isfinite(new))),interior_blocked=int(blocked),changed_pixels=int(delta),ok=bool(blocked==0 and delta<=2))
 print('Dedicated',[(n,m['ok']) for n,m in parts.items()],flush=True)
 return stats,parts
def run(task):
 st=time.time();folder=Path(task)
 if not folder.exists():folder=D.parent/'examples'/task
 plan=load(folder/'plan.json')
 root=ROOT/'v26/back.stl'
 origin=Mesh(root)
 bed=np.asarray(plan['size'],dtype=float);bed=np.broadcast_to(bed,(3,))
 margin=float(plan['margin'])
 print(task,'bed',bed,'margin',margin,flush=True)
 parts=plan['parts'];joints=plan['joints'];pins=plan.get('pins') or plan.get('keys') or joints
 details={};models=[];pegs=[]
 report=D/(folder.name+'_verification.json')
 result=dict(plan=sha(folder/'plan.json'),source=sha(root),size_mm=bed.tolist(),margin_mm=margin,files=details)
 for i,spec in enumerate(parts+list(pins)):
  ispin=i>=len(parts)
  key=('K%02d'%(i-len(parts)+1)) if ispin else spec['name']
  key=Path(key).stem
  a=Mesh(folder/'assembly'/(key+'.stl'));b=Mesh(folder/'print'/(key+'.stl'))
  (pegs if ispin else models).append(a)
  qa=a.check();qb=b.check();trans=fit(a,b,spec,bed,margin)
  details[key]=dict(assembly=qa,printed=qb,alignment=trans,ok=bool(qa['ok'] and qb['ok'] and trans['ok']))
  print(key,details[key]['ok'],'CGAL',qa['cgal_pairs'],qb['cgal_pairs'],'fit',trans.get('ok'),np.round(np.ptp(b.v,axis=0),3),flush=True)
  save(report,result)
 assert len(joints)==len(pegs)
 beams=[Beam((a.v,a.f)) for a in models]
 result['joints']=[]
 for i,(spec,pin) in enumerate(zip(joints,pegs)):
  q=joint(spec,i,pin,models,beams,None)
  result['joints'].append(q)
  print(pin.name,'fit',q['ok'],q['static_cgal_pairs'],[b['insertion_sweep_cgal_pairs'] for b in q['both_sides']],flush=True)
 pin_clashes=[]
 for p,q in itertools.combinations(pegs,2):
  if np.all(p.v.min(0)<q.v.max(0)) and np.all(q.v.min(0)<p.v.max(0)):
   if cgal_tests(p,q.v,q.f):pin_clashes.append([p.name,q.name])
 result['pin_pin_collisions']=pin_clashes
 scale=float(plan.get('scale',1))
 out=sum(a.vol for a in models)
 tenons=sum(a.vol for a in pegs)
 nominal=origin.vol*scale**3;removed=sum(t['removed_mm3'] for t in result['joints'])
 err=nominal-out-removed
 result['volume']=dict(units='mm3',source_scaled=nominal,parts=out,removed_measured=nominal-out,removed_predicted=removed,remaining_void_after_pins=nominal-out-tenons,tenons=tenons,assembly_with_pins=out+tenons,discrepancy=err,ok=bool(abs(err)<max(.08,nominal*2e-7)))
 print('Volume delta',err,flush=True)
 save(report,result)
 result['envelope'],result['protection']=envelope(scale,origin,models,joints,plan)
 result['ok']=bool(all(x['ok'] for x in list(details.values())+result['joints']+[result['volume'],result['envelope']]+list(result['protection'].values())) and len(pin_clashes)==0)
 result['seconds']=time.time()-st
 result['scope']='Digitized part checks in nominal settings. Swept solid is a convex upper bound for one pin entering either separated face along the specified, possibly oblique, insertion direction; whole assembly sequence, support, print distortion and material behavior require physical verification.'
 save(report,result)
 print('Finished',task,result['ok'],round(result['seconds'],2),flush=True)
 return result['ok']
if __name__=='__main__':
 if len(sys.argv)<2:raise SystemExit('python -B verify.py 180 220 256')
 ok=[run(task) for task in sys.argv[1:]];sys.exit(0 if all(ok) else 2)
