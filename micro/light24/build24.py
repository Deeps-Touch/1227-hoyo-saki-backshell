"""v2.4. Aperture-constrained light shell. Run from project root with python -B."""
from pathlib import Path
import os,sys,json
D=Path(__file__).resolve().parent
ROOT=D.parents[1]
os.chdir(ROOT)
os.environ.update(TEMP=str(D),TMP=str(D),OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',PYTHONDONTWRITEBYTECODE='1')
sys.path[:0]=[str(ROOT/k) for k in ('code','micro','micro/topfix','libs','validation/libs')]
import shell_engrave as im
import topfix
from fabricate import *
from scipy.spatial import cKDTree
from scipy.spatial.distance import cdist
from scipy.ndimage import gaussian_filter1d
from shapely import Polygon as Poly
P=Path('v24')
glyph=Path('micro/glyph22')
read=im.read
orig=read('v3rev/settings.json')
class Ultra(ShellWall):
 def __init__(self,g):
  super().__init__(g,**orig['thickness'])
  self.map[1].fill(0)
  a=np.arange(0.,360.,.08);self.lip=cKDTree(g.point(g.rim(a),a))
 def zones(self,X):
  lip=self.lip.query(X,k=1)[0]
  weight=ramp((lip-12)/15)
  # Exact stock mounting pads and all four transverse bores, including the shallow dots.
  for k in 'AB':
   H=hardware.pose(k);r=np.linalg.norm(X-H[:3,3],axis=1)
   weight=np.minimum(weight,ramp((r-29)/17))
  # Keep the cartouche and first perimeter beyond it, measured in its own frame.
  Q=(X-im.T)@im.R
  b=np.maximum(abs(Q)-[44.,23.,14.],0)
  weight=np.minimum(weight,ramp(np.linalg.norm(b,axis=1)/14.))
  # Crown contour loft and tongue-root patch use immutable stock shell thickness.
  u,v=(chart(X)*2+640).T
  d=np.hypot(np.maximum(abs(u-631.)-65,0.),np.maximum(abs(v-290.)-50,0.))
  weight=np.minimum(weight,ramp(d/28))
  x,y,z=((X-self.T)@self.R).T
  d=np.linalg.norm(np.maximum(abs(np.c_[x,y+3,z])-[30.,20.,15.],0),axis=1)
  return np.minimum(weight,ramp(d/14))
 def __call__(self,X):
  old=super().__call__(X);f,_,_=self.feature(X)
  return old+(2.+1.6*f-old)*self.zones(X)
def opening_plan(rows):
 p=np.array([r['profile_mm'] for r in rows]);C=np.array([r['center'] for r in rows])
 u=np.array([r['u'] for r in rows]);v=np.array([r['v'] for r in rows]);n=np.array([r['n'] for r in rows])
 # Use supporting planes normal to the chord joining neighbouring centres. Protect
 # at least 6 mm even at +/-5 mm from the fitted ring planes in both openings.
 i,j=np.triu_indices(len(C),1);d=C[j]-C[i];D=np.linalg.norm(d,axis=1);dk=d/D[:,None]
 X=p@np.stack([u,v],axis=1)
 wi=np.einsum('mni,mi->mn',X[i],dk).max(1)
 wj=-np.einsum('mni,mi->mn',X[j],dk).min(1)
 di=np.abs(np.sum(n[i]*dk,axis=1));dj=np.abs(np.sum(n[j]*dk,axis=1))
 limit=(D-6.-5.*(di+dj))/np.maximum(wi+wj,.01)
 scale=np.full(len(C),1.52)
 np.minimum.at(scale,i,limit);np.minimum.at(scale,j,limit)
 scale=np.floor(100*scale)/100
 scale[[5,6]]=1.
 # Preserve the two rings closest to the replaceable cartouche and use matching sizes
 # on opposite pairs of the tight inner row.
 for a,b in [(60,68),(63,66),(64,65),(10,15),(25,27),(53,55),(16,20)]:
  scale[a]=scale[b]=min(scale[a],scale[b])
 gap=D-wi*scale[i]-wj*scale[j]-5*(di+dj)
 assert np.min(gap)>5.99 and np.min(scale)>=1.
 area=np.array([Poly(a).area for a in p])
 data=[dict(id=r['id'],center=r['center'],u=r['u'],v=r['v'],n=r['n'],profile_mm=(a*s).tolist(),extents_mm=np.ptp(a*s,axis=0).tolist(),scale=float(s)) for r,a,s in zip(rows,p,scale)]
 k=gap.argmin()
 info=dict(count=len(rows),min_projected_gap_at_pm5_mm=float(gap.min()),pair=[int(i[k]),int(j[k])],scale_factors=scale.tolist(),planar_area_original_mm2=float(area.sum()),planar_area_modified_mm2=float(area@(scale**2)))
 return data,info
def loft24(run):
 g=touch_edge(prep(Skin.load(orig['surface_dir']+'/model.npz')))
 th=Ultra(g)
 _,cache=loft(g,th,orig['radial_samples'],orig['max_step_mm'])
 body,meta=topfix.smooth_loft(g,th,cache,orig['radial_samples'])
 body+=tongue();body-=datums()
 stats(body,'light loft')
 rows,plan=opening_plan(read(orig['hole_table']))
 write(run/'vents.json',rows);write(run/'design.json',dict(top=meta,openings=plan))
 body-=vents(str(run/'vents.json'))
 stats(body,'vented')
 assert body.genus()==69 and body.status()==md.Error.NoError
 a=body.to_mesh64()
 np.savez(run/'blank.npz',V=a.vert_properties,F=a.tri_verts)
def build24(run):
 run.mkdir(exist_ok=True,parents=True)
 if not (run/'blank.npz').is_file():loft24(run)
 c=read('v3rev/settings.json');c['hole_table']=str((run/'vents.json').as_posix())
 c['panel_reduction_mm']=1.5
 c['light_design']=dict(wall_mm=2.,rib_mm=3.6,protected_thickness=c['thickness'].copy(),rim_full_mm=12,transition_after_rim_mm=15,lock_full_radius_mm=29,transition_after_lock_mm=17,badge_full_xyz_mm=[44,23,14],badge_transition_mm=14,scale_by_id=read(run/'design.json')['openings']['scale_factors'])
 write(run/'settings.json',c);write(run/'datum.json',read('v3rev/datum.json'))
 im.BASE=run
 obj=im.build(c['incised'],run,glyph)
 l=obj.to_mesh64();np.savez(run/'signed.npz',V=l.vert_properties,F=l.tri_verts)
def output(run,which):
 c=read(run/'settings.json')
 m=np.load(run/'signed.npz')
 obj=solid(m['V'][:,:3],m['F'])
 if which=='back':
  obj-=fasteners(**c['fasteners'])
  return cutsolve(run,'back',obj,c,73)
 return cutsolve(run/'solid','solid',obj,c,69,False)
if __name__=='__main__':
 cmd=sys.argv[1] if len(sys.argv)>1 else 'all'
 if cmd in ['all','build']:build24(P)
 if cmd in ['all','back']:output(P,'back')
 if cmd in ['all','solid']:output(P,'solid')
