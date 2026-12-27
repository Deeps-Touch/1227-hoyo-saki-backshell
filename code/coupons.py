"""Small shop samples. The curved lettering is clipped directly from the full print mesh."""
from fabricate import *
from shapely.geometry import LineString,Point,box
from shapely.ops import unary_union
def lettering(src):
 m=tm.load_mesh(src)
 q=solid(m.vertices,m.faces).transform(np.c_[M.T,ctr])
 d=json.load(open('detail/local/interior.json'))['nameplate']
 R=np.array(d['axes_as_columns']);T=np.array(d['mean_of_corners_mm'])
 block=extrude2(box(-31,-15.8,31,15.8).buffer(.9,quad_segs=5),-15,18)
 out=q^block.transform(np.c_[R,T])
 return out
def gauge():
 # A single chamfer at the upper left distinguishes the narrow end even if print resolution is low.
 base=Polygon([(-34,-12),(34,-12),(34,12),(-31,12),(-34,9)]).buffer(-.9,quad_segs=8).buffer(.9,quad_segs=8)
 pts=[((-1,2),(1,2)),((1,2),(1,0)),((1,0),(1,-2)),((-1,-2),(1,-2)),((-1,0),(-1,-2)),((-1,0),(-1,2)),((-1,0),(1,0))]
 seg={'0':'012345','2':'01643','3':'01623','4':'5612','6':'056432','8':'0123456'}
 holes=[];cuts=[]
 for i in range(7):
  x=(i-3)*9.5;d=2+i*.2
  holes.extend([Point(x,7).buffer(d/2,quad_segs=16),LineString([(x-1.4,.5),(x+1.4,.5)]).buffer(d/2,quad_segs=12)])
  l,r=('%0.1f'%d).split('.')
  cuts.append(Point(x,-8.55).buffer(.36,quad_segs=8))
  for num,dx in [(l,-1.99),(r,1.99)]:
   for s in seg[num]:cuts.append(LineString(np.array(pts[int(s)])+[x+dx,-6.6]).buffer(.275,quad_segs=5))
 p=base-unary_union(holes)
 top=extrude2(p,0,3.5)
 top-=Man.batch_boolean([extrude2(v,3.1,4) for v in unary_union(cuts).geoms],md.OpType.Add)
 return top.transform(np.c_[M.T,ctr])
if __name__=='__main__':
 dest=Path(sys.argv[1])
 for name,m,n in [('gauge',gauge(),14),('letter',lettering(dest/'back.stl'),0)]:
  print('sample',name,m.genus(),m.num_tri(),m.volume())
  cutsolve(dest,name,m,{},n)
