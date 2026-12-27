"""Probe an in-memory loft along the local nameplate axis."""
from project20 import BODY
from fabricate import *
from embreex import rtcore_scene,mesh_construction
D=json.load(open('detail/local/interior.json'))['nameplate']
R=np.array(D['axes_as_columns']);T=np.array(D['mean_of_corners_mm'])
def trace(V,F,X,Y,from_inside=True):
 p=np.stack([X,Y,np.full_like(X,(-23. if from_inside else 23.),dtype=float)],axis=-1).reshape(-1,3)
 d=np.array([0,0,1 if from_inside else -1],dtype='f')
 o=np.ascontiguousarray((V-T)@R,'f')
 scene=rtcore_scene.EmbreeScene();mesh0=mesh_construction.TriangleMesh(scene,o,np.ascontiguousarray(F,'i'))
 hit=scene.run(np.ascontiguousarray(p,'f'),np.broadcast_to(d,p.shape).copy(),output=True)
 return np.where(hit['primID']>=0,(hit['tfar']-23.)*d[-1],np.nan).reshape(X.shape)

def blank(config):
 # Turn off only the pre-v2.0 cartouche field, retaining the panel/reinforcement map.
 g=touch_edge(prep(Skin.load(config['surface_dir']+'/model.npz')))
 th=ShellWall(g,**config['thickness'])
 th.map[1].fill(0)
 obj,_=loft(g,th,count=config['radial_samples'],step=config['max_step_mm'])
 obj+=tongue()
 obj-=datums()
 obj-=vents(config['hole_table'],config['hole_scale'])
 assert obj.genus()==69 and obj.status()==md.Error.NoError
 b=obj.to_mesh64()
 return b.vert_properties[:,:3],b.tri_verts
