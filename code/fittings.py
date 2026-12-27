from build import *
from scipy.ndimage import gaussian_filter1d
from scipy.interpolate import CubicSpline
from scipy.spatial.transform import Rotation
from shapely.geometry import Polygon
def insert():
 d=json.load(open('detail/local/tongue_fit.json'))
 R=Rotation.from_matrix(d['axes_as_columns']).as_matrix()
 T=np.array(d['origin_chord_between_shoulders'])
 return d,R,T
def touch_edge(g):
 # Replace the optically visible inward lip with the independently observed main-shell rim below it.
 d,R,T=insert();a=np.arange(len(g.edge))*360/len(g.edge)
 idx=np.where((a>226.)&(a<251.8))[0];B=a[idx];t=g.edge[idx].copy()
 for _ in range(5):
  X=(g.point(t,B)-T)@R;Y=(g.point(t+.12,B)-T)@R
  target=-.59-.11*(X[:,0]/24)**2
  t-=.12*(X[:,1]-target)/(Y[:,1]-X[:,1])
 f=ramp((12.9-abs(B-238.86))/2.35)
 g.edge[idx]=(1-f)*g.edge[idx]+t*f
 g.edge=gaussian_filter1d(g.edge,1.7,mode='wrap')
 return g
class ShellWall(Thickness):
 def __init__(self,g,*args,**kwargs):
  super().__init__(g,*args,**kwargs)
  self.d,self.R,self.T=insert()
 def __call__(self,X):
  t=super().__call__(X)
  x,y,z=((X-self.T)@self.R).T
  patch=ramp((28.2-abs(x))/3.3)*ramp((y+21)/5)*ramp((z+25)/10)
  return t+(7.35-t)*patch
def tongue(extra=0.):
 d,R,T=insert();a,b,c,k=d['parametric']['abcd'];w=d['width_mm']*.5
 x=np.linspace(-w,w,101);u=x/w
 y=d['lateral_height_mm']+(1-u*u)*(a+b*u+c*u*u)
 poly=Polygon(np.vstack([np.c_[x,y],[w,-6.3],[-w,-6.3]])).buffer(-1.55,quad_segs=6).buffer(1.55,quad_segs=6)
 base=extrude2(poly,-3.5,0).refine_to_length(1.25)
 def deform(P):
  P=np.array(P);x,y,z=P.T
  P[:,2]+=k*(1-(x/w)**2)+0.25*ramp((-y)/4.0)
  return P@R.T+T
 return base.warp_batch(deform)
def legend(g,th,body,depth=.55):
 d=json.load(open('detail/local/interior.json'))['nameplate']
 R=np.array(d['axes_as_columns']);T=np.array(d['mean_of_corners_mm'])
 width,height=d['dimensions_mm']
 shape=badge.outline(width,height)
 solids=[extrude2(poly,-depth,.62) for poly in shape.geoms]
 whole=Man.batch_boolean(solids,md.OpType.Add).refine_to_length(.65)
 from embreex import rtcore_scene,mesh_construction
 s=rtcore_scene.EmbreeScene()
 b=body.to_mesh64()
 md0=mesh_construction.TriangleMesh(s,np.asarray(b.vert_properties[:,:3],'f'),np.asarray(b.tri_verts,'i'))
 def conform(v):
  q=np.asarray(v)-[width/2,height/2,0];z=q[:,2].copy();q[:,2]=-15.
  origin=q@R.T+T
  direction=np.broadcast_to(R[:,2],origin.shape).copy()
  hit=s.run(np.ascontiguousarray(origin,'f'),np.ascontiguousarray(direction,'f'),output=True)
  d=hit['tfar'].astype(float)
  assert np.all(hit['primID']>=0) and d.min()>4 and d.max()<27
  return origin+direction*(d+z)[:,None]
 return whole.warp_batch(conform)
def datums():
 cuts=[];q=json.load(open('detail/local/detail_points.json'))
 for k in ['A','B']:
  H=hardware.pose(k)
  # small shallow feature references, do not drill shell at these secondary dots
  for name,p in q[k].items():
   if name not in ['small','large','big']:continue
   v=np.array(p['world']);r=.65 if name=='small' else 1.05
   cuts.append(Man.sphere(r,20).translate(v+H[:3,2]*(r-.32)))
  L=extrude2(LineString([(15.65,-5.09),(15.65,3.94)]).buffer(.215,quad_segs=6),-.09,1.01).transform(H[:3])
  cuts.append(L)
 return Man.batch_boolean(cuts,md.OpType.Add)
def construct(where='fine',res=768,step=1.14,light=0.,with_logo=True,config=None):
 config=config or {}
 g=touch_edge(prep(Skin.load(where+'/model.npz')));th=ShellWall(g,light=light,**config.get("thickness",{}))
 obj,cache=loft(g,th,count=res,step=step)
 stats(obj,'loft')
 obj+=tongue()
 stats(obj,'tongue')
 if with_logo:
  text=legend(g,th,obj,config.get("relief_mm",.55));stats(text,'inscription')
  obj+=text;stats(obj,'raised')
 obj-=datums()
 obj-=vents(config.get('hole_table',os.environ.get('HOLES','vents/A69_cad.json')),config.get('hole_scale',1.))
 stats(obj,'apertures')
 return g,th,obj
if __name__=='__main__':
 g,th,obj=construct()
 P=Path('draft')
 q=(obj-fasteners()).simplify(.008)
 stats(q,'test fit')
 stl=mesh(q);stl.export(P/'features.stl')
 print('pieces',len(q.decompose()))



