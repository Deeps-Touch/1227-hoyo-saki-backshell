"""Splayed gill apertures over two continuous secondary ribs and one spine."""
from polar import *
from scipy.spatial import cKDTree
import topfix,shell_engrave as im
root=Path('v26');folder=root/'design';folder.mkdir(parents=True,exist_ok=True);im.BASE=folder
rimtree=cKDTree(P)
def rise(u):return .19*(np.sqrt(u*u+90)-9.48683)+.00145*u**2
def track(s):return 74+.0013*s*s-.085*s
def outer(s):return 143+.00050*s*s-.063*s
def smooth(d,width=5.0):
 return ramp((width+1.6-abs(d))/3.9)
class Wing(ShellWall):
 def __call__(self,X):
  prev=super().__call__(X)
  uv=chart(X)
  x,y=uv.T;u=abs(x);s=y+rise(u)
  alpha=ramp((rimtree.query(uv)[0]-42)/19)*ramp((y+137)/26)*ramp((172-y)/21)
  # A graduated return to the stock inner surface at the rim and crown.
  d=smooth(u,7.0)
  d=np.maximum(d,smooth(u-track(s),5.35))
  d=np.maximum(d,smooth(u-outer(s),4.5))
  for position in [(.46*track(s)+4),.50*(track(s)+outer(s))]:
   d=np.maximum(d,.82*smooth(u-position,3.8))
  for mid in [-99.5,-64.5,-29.5,5.5,40.5,75.5,110.5,145.5]:
   b=smooth(s-mid,3.45)
   d=d+(1-d)*b*(.88 if mid in [-99.5,5.5,110.5] else .60)
  return prev+(2.14+3.26*d-prev)*alpha
def apertures():
 paths=[];spec=[]
 for i,s in enumerate(np.arange(-117,166,35)):
  stop=[92,123,147,163,180,188,191,189,178][i]
  start=[20,15,12,11,11,11,12,15,21][i]
  for j,(a,b) in enumerate([(start,min(track(s)-7,stop)),(track(s)+7,min(outer(s)-6,stop)),(outer(s)+6,stop)]):
   if b-a<21:continue
   m=[.46*track(s)+4,.50*(track(s)+outer(s)),0][j]
   valid=m-a>=19 and b-m>=19
   for a1,b1 in ([(a,m-5.65),(m+5.65,b)] if valid else [(a,b)]):
    for sign in [-1,1]:
     t=np.linspace(0,np.pi*2,128,endpoint=False)
     l=np.sign(np.cos(t))*abs(np.cos(t))**.80
     w=np.sign(np.sin(t))*abs(np.sin(t))**.80
     half=[6.7,9.35,10.3,10.55,10.8,10.55,10.25,9.6,7.25][i]*[1,.948,.795][j]
     r=(a1+b1)/2+(b1-a1)*l/2
     h=half*w*(1.-.245*l)*min(.84,(b1-a1)/26)
     uv=np.c_[r*sign,s-rise(r)+h]
     contour=Polygon(uv).buffer(-2.65,quad_segs=12).buffer(2.65,quad_segs=12)
     assert contour.is_valid and edge.contains(contour)
     gap=edge.boundary.distance(contour)
     poly=np.asarray(contour.exterior.coords)[:-1]
     if gap<42:print('small rim gap',i,j,sign,gap)
     paths.append(poly)
     spec.append(dict(row=i,section=j,side=sign,edge_uv=gap,uv=poly.tolist()))

 return paths,spec
def tool(uv):
 t,a=back(np.vstack([uv,uv.mean(0)]))
 c=g.point(t,a);n=g.normal(t,a);J=len(uv)
 V=np.vstack([c[:-1]-n[:-1]*11,c[:-1]+n[:-1]*10,c[-1]-n[-1]*11,c[-1]+n[-1]*10])
 i=np.arange(J);j=(i+1)%J
 F=np.vstack([np.c_[i,j,j+J],np.c_[i,j+J,i+J],np.c_[i,np.full(J,2*J),j],np.c_[i+J,j+J,np.full(J,2*J+1)]])
 if tm.Trimesh(V,F,process=False).volume<0:F=F[:,::-1]
 return solid(V,F)
def main():
 paths,spec=apertures()
 cfg=im.read('final2.json');cfg.pop('relief_mm');cfg['incised']=im.read('micro/style.json')
 cfg.update(hole_table='v26/design/slots.json',panel_reduction_mm=1.36,design='split fins, continuous central rib, curved columns and arched bridges',panel_mm=2.14,primary_rib_mm=5.40)
 th=Wing(g,**cfg['thickness']);th.map[1].fill(0)
 distances=[]
 for side in (0,1):
  clouds=[]
  for p in paths:
   t,a=back(p);c=g.point(t,a);clouds.append(c-side*g.normal(t,a)*th(c)[:,None])
  trees=list(map(cKDTree,clouds))
  distances.append(min((float(trees[i].query(clouds[j])[0].min()),i,j) for i in range(len(paths)) for j in range(i)))
 metrics=dict(vents=len(paths),min_uv_rim=min(x['edge_uv'] for x in spec),sampled_clearance_mm=distances,nominal_panel_mm=2.14,primary_web_mm=5.40,guard_band_uv=42)
 print(metrics,flush=True)
 if 'test' in sys.argv:return
 assert metrics['min_uv_rim']>=42 and min(d[0] for d in distances)>5
 im.write(folder/'slots.json',spec);im.write(folder/'metrics.json',metrics)
 _,cache=loft(g,th,1024,.86)
 body,info=topfix.smooth_loft(g,th,cache,1024);print(info,flush=True)
 body+=tongue();body-=datums()
 tools=Man.batch_boolean([tool(p) for p in paths],md.OpType.Add)
 stats(tools,'vent cutters')
 body-=tools;stats(body,'blank')
 assert body.genus()==len(paths) and body.status()==md.Error.NoError
 m=body.to_mesh64();np.savez(folder/'blank.npz',V=m.vert_properties[:,:3],F=m.tri_verts)
 obj=im.build(cfg['incised'],root,Path('micro/glyph22'))
 im.write(root/'settings.json',cfg);im.write(root/'datum.json',im.read('v3rev/datum.json'))
 im.cutsolve(root,'back',obj-im.fasteners(**cfg['fasteners']),cfg,len(paths)+4)
 im.cutsolve(root/'solid','solid',obj,cfg,len(paths),do3mf=False)
if __name__=='__main__':main()
