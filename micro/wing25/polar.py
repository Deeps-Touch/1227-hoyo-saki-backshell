import sys
sys.path[:0]=['code','micro']
from fittings import *
g=touch_edge(prep(Skin.load('cap3/model.npz')))
a=np.arange(3600)*.1
P=chart(g.point(g.rim(a),a))
from shapely.geometry import Polygon
edge=Polygon(P)
if __name__=='__main__':
 print('locks',chart(np.array([hardware.pose(k)[:3,3] for k in 'AB'])))
 print('rim',P.min(0),P.max(0))
 field=json.load(open('detail/local/interior.json'))['nameplate']
 print('plate',chart(np.array([field['mean_of_corners_mm']])))
 for y in range(-185,211,15):
  seg=edge.intersection(LineString([[-300,y],[300,y]]));print(y,np.round(seg.bounds,2)[::2])
