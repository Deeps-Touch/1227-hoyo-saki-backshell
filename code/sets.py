"""Match the real two-latch datum, prepare dimensional inspection and printable subassemblies."""
from exact import *
from shapely import Polygon
def outline_strip():
 # Coordinates (v towards lettering, w towards opening) in the latch datum frame.
 # Follow the central rib below both hardware pads. Keep edges clear of perforations.
 sides=[(35,-26,23),(6,-26,23),(-18,-25,22),(-30,-24,20),(-43,-23,11),(-58,-23,4),(-80,-23,0),(-116,-23,-4.5),(-137,-23,-4.5),(-160,-22,-3),(-195,-22,-3)]
 poly=Polygon([(v0,w) for w,v0,v1 in sides]+[(v1,w) for w,v0,v1 in reversed(sides)])
 p=poly.buffer(-3.2,quad_segs=7).buffer(3.2,quad_segs=7)
 L=extrude2(p,-200,200)
 # World = [U,V,W]*local + C ; cutter XY = V,W, extrusion = U.
 return L.transform(np.column_stack([M[1],M[2],M[0],ctr]))
def local_pose(k):
 H=hardware.pose(k)
 R=M@H[:3,:3];T=M@(H[:3,3]-ctr)
 return np.c_[R,T]
def world_to_local(mm):
 return np.c_[M,-M@ctr]
def make_test(out='draft/jig'):
 dest=Path(out);dest.mkdir(exist_ok=True,parents=True)
 g,th,obj=construct()
 for h in 'AB':
  print(h,local_pose(h).round(4))
 parts={'fitting':obj-fasteners(),'blank':obj,'short':(obj^outline_strip())-fasteners(),'transfer':obj^outline_strip()}
 for name,src in parts.items():
  q=src.transform(world_to_local(src));stats(q,name)
  m,info=finish(q)
  print('bounds',m.extents.round(2),'mass proxy',m.volume/1000,'genus',info['handles'])
  m.export(dest/(name+'.stl'))
if __name__=='__main__':make_test()
