"""Measured-frame curved engraved cartouche in millimetres. Run from project root."""
from project20 import BODY
from fabricate import *
from inspectbase import D,R,T,trace,blank
import shapely as sp
from shapely import affinity,Polygon
import igl.triangle as tri
from scipy.spatial import cKDTree
BASE=Path('micro');W,H=D['dimensions_mm']
def read(name):return json.loads(Path(name).read_text(encoding='utf-8-sig'))
def plane(V,F,thickness):
 # Reconstruct a smooth datum from the opposite, untouched exterior. Fit an
 # offset surface along the actual normals with XY coordinates in the badge frame.
 X,Y=np.meshgrid(np.arange(-47.,47.01,.6),np.arange(-23.,23.01,.6))
 Z=trace(V,F,X,Y,False).astype('d')
 def vander(x,y):
  return np.array([((x/46.)**i)*((y/22.)**j) for i in range(7) for j in range(7-i)]).T
 ok=np.isfinite(Z)
 x,y,z=X[ok],Y[ok],Z[ok];A=vander(x,y)
 for i in range(3):
  k=np.linalg.lstsq(A,z,rcond=None)[0];keep=abs(A@k-z)<.25
  x,y,z,A=x[keep],y[keep],z[keep],A[keep]
 dzdx=(vander(x+.001,y)-vander(x-.001,y))@k*500
 dzdy=(vander(x,y+.001)-vander(x,y-.001))@k*500
 dz=thickness/np.sqrt(1+dzdx**2+dzdy**2)
 a=vander(x+dz*dzdx,y+dz*dzdy);b=z-dz
 coef=np.linalg.lstsq(a,b,rcond=None)[0]
 assert len(z)>5000
 print('offset fit samples',len(z),'residual p95 mm',np.percentile(abs(a@coef-b),95),flush=True)
 def evaluate(u):return vander(u[:,0],u[:,1])@coef
 return evaluate,coef
def polys(s):
 return [p for p in sp.get_parts(s) if p.geom_type=='Polygon' and p.area>.00001]
def loop(d):
 for p in polys(d):
  for ring in [p.exterior,*p.interiors]:
   yield np.asarray(ring.coords)[:-1,:2]
def tess(parts,spacing):
 # Planar constrained faces. Parallel contour rings encode bevel and sidewall.
 pts=[];edges=[];cs=[];n=0
 for geom,h in parts:
  for ring in loop(sp.segmentize(geom,spacing)):
   ids=np.arange(n,n+len(ring));n+=len(ring)
   pts.append(ring);edges.append(np.c_[ids,np.roll(ids,-1)]);cs.append(np.full(len(ids),h))
 q=np.vstack(pts);e=np.vstack(edges);heights=np.hstack(cs)
 x0,y0,x1,y1=parts[0][0].bounds
 x,y=np.meshgrid(np.arange(x0+.3,x1,spacing),np.arange(y0+.3,y1,spacing*.866))
 x[::2]+=spacing/2;grid=np.c_[x.ravel(),y.ravel()]
 grid=grid[sp.contains_xy(parts[-1][0],grid[:,0],grid[:,1])]
 if len(grid):
  grid=grid[cKDTree(q).query(grid)[0]>spacing*.31]
  q=np.vstack([q,grid]);heights=np.r_[heights,np.full(len(grid),parts[-1][1])]
 assert len(np.unique(q,axis=0))==len(q),'coincident boundaries'
 u,f,_,_,_=tri.triangulate(q,e,np.empty((0,2)),flags='pQY')
 assert len(q)==len(u) and np.array_equal(u,q)
 c=u[f].mean(1)
 f=f[sp.contains_xy(parts[0][0],c[:,0],c[:,1])]
 return u,f,heights
def emboss(poly,samples,base_height,spacing):
 # Geometry graph surface on the (x right, y down, z into shell) frame.
 # Return closed oriented manifold between graph and constant rear depth.
 u,f,z=tess(samples,spacing)
 # Re-triangulate back without the inner contours. Boundary order is identical.
 w,g,_=tess([samples[0]],spacing)
 nb=len(u);sides=[]
 m=0
 for l in loop(sp.segmentize(samples[0][0],spacing)):
  h=np.arange(m,m+len(l));j=np.roll(h,-1);m+=len(l)
  sides.extend([np.c_[h,j,j+nb],np.c_[h,j+nb,h+nb]])
 assert np.array_equal(u[:m],w[:m])
 P=np.vstack([np.c_[u,z],np.c_[w,np.full(len(w),base_height)]])
 I=np.vstack([f[:,::-1],g+nb,*sides])
 if base_height<z.min():I=I[:,::-1]
 b=solid(P,I)
 assert b.status()==md.Error.NoError and b.volume()>0,(b.status(),b.volume())
 return b
def clean(p):
 return sp.orient_polygons(sp.remove_repeated_points(p,tolerance=.0009))
def disk(p,depth,lip,width,grid,margin=-.8):
 solids=[]
 for a in polys(clean(p)):
  # At the mouth the transition is wider than the draft; the narrowest
  # lines get a smaller break so their counters remain open.
  code=None
  for mul in (1.,.65,.38,.19,.095):
   rings=[(a,0.)]
   for x,h in [(lip*mul,lip*mul),(width*mul,depth-lip*.66*mul),((width+lip*.6)*mul,depth)]:
    s=clean(a.buffer(-x,quad_segs=3,join_style=2,mitre_limit=1.6).simplify(.001))
    if not s.is_valid or s.is_empty or len(polys(s))!=1 or not rings[-1][0].contains_properly(s) or len(s.interiors)!=len(a.interiors):break
    rings.append((s,h))
   if len(rings)==4:
    code=rings;break
  if not code:code=[(a,depth)]
  q=emboss(a,code,margin,grid)
  solids.append(q)
 assert solids
 return Man.batch_boolean(solids,md.OpType.Add)
def fileparts(src):
 a={}
 for name in ['letters','border','divider','tail']:
  p=src/(name+'.geojson')
  if not p.exists():continue
  geom=sp.from_geojson(p.read_text(encoding='utf-8-sig'))
  a[name]=clean(affinity.translate(geom,-W/2,-H/2))
 return a
def field(c):
 # The base perimeter is distinct from the rectangle inscribed on it.
 from scipy.interpolate import CubicSpline
 pts=np.array(c['field_xy'])
 d=np.r_[0,np.cumsum(np.linalg.norm(np.diff(pts,axis=0),axis=1))]
 return clean(Polygon(CubicSpline(d,pts,axis=0,bc_type="periodic")(np.arange(0,d[-1],.43))).simplify(.009))
def register(u,c):
 # Interpolate through the observed border, divider and lower edge rails.
 x=u[:,0]*(53.90/W)-.10
 r=x/27.;t=(u[:,1]+H/2.0)/H
 a,b,d=[k[0]+r*(k[1]+r*k[2]) for k in c['rail_y']]
 mid=12.955/H
 y=(1-t)*a+t*d+t*(1-t)*(b-(1-mid)*a-mid*d)/(mid*(1-mid))
 return np.column_stack([x,y,u[:,2]])
def build(cfg,out,src,config):
 V,F=blank(config);body=solid(V,F)
 shape=field(cfg)
 z,coef=plane(V,F,5.50+cfg['step'])
 f0=shape;parts=[(f0,.35),(clean(f0.buffer(-.085)),.105),(clean(f0.buffer(-.19)),.024),(clean(f0.buffer(-.30)),0.)]
 base=emboss(shape,parts,4.15,.78)
 print('plinth',base.num_tri(),base.genus(),flush=True)
 glyph=fileparts(src)
 assert set(glyph)==set(cfg['depth']), 'Missing or unexpected glyph layer'
 cuts=[]
 for name,geo in glyph.items():
  if geo.is_empty:continue
  assert shape.contains_properly(geo),name
  fine=name in ('divider','tail')
  cut=disk(geo,cfg['depth'][name],.016 if fine else .048,.033 if fine else .086,.42 if fine else .54)
  stats(cut,name)
  cuts.append(cut)
 def warp(v):
  u=np.array(v);u[:,2]+=z(u)-cfg['rise_per_mm']*u[:,1]
  return u@R.T+T
 # Cutting into the top after both surfaces have been warped preserves draft.
 base=base.warp_batch(warp)
 plate=body+base;stats(plate,'body+panel')
 for cut in cuts:
  plate-=cut.warp_batch(lambda v:warp(register(np.array(v),cfg)))
 stats(plate,'incised')
 assert plate.genus()==69 and plate.status()==md.Error.NoError
 out.mkdir(exist_ok=True,parents=True)
 write(out/'offset.json',dict(coef=coef.tolist(),nameplate=D,settings=cfg))
 return plate
def assemble(out,coupon=False):
 if out.exists():
  raise FileExistsError(f"Output already exists at {out}. Move it before rebuilding.")
 cfg=read(BASE/'style.json')
 config=read('final2.json')
 config.pop('relief_mm')
 config['incised']=cfg
 config['panel_reduction_mm']=0.0
 obj=build(cfg,out,BASE/'glyph',config)
 write(out/'settings.json',config)
 write(out/'datum.json',dict(origin_mm=ctr.tolist(),world_to_print_rotation_rows=M.tolist(),
        A=local_pose('A').tolist(),B=local_pose('B').tolist()))
 model=obj-fasteners(**config['fasteners'])
 if coupon:
  block=extrude2(sp.box(-44.8,-21.5,44.8,21.5).buffer(.85,quad_segs=6),-22.,22.)
  patch=model^block.transform(np.c_[R,T])
  assert patch.genus()==0
  cutsolve(out,'badge',patch,config,0)
 cutsolve(out,'back',model,config,73)
if __name__=='__main__':
 parser=argparse.ArgumentParser(description="Build the 59 cm reference shell with recessed lettering.")
 parser.add_argument('--coupon',action='store_true',help='Also cut a separate curved print test coupon')
 args=parser.parse_args()
 assemble(BODY,args.coupon)
