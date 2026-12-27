"""Analytical STL tests, including a million-face optional stress case."""
from check import *
import trimesh
root=HERE/'tests'/time.strftime('%Y%m%d_%H%M%S')
root.mkdir(parents=True)
def case(name,mesh,**opts):
    p=root/(name+'.stl')
    if isinstance(mesh,trimesh.Trimesh):tri=np.array(mesh.triangles)
    else:tri=np.array(mesh,float)
    B=np.zeros(len(tri),dtype=BIN);B['v']=tri
    with p.open('wb') as f:f.write(bytes(80)+struct.pack('<I',len(tri)));B.tofile(f)
    return audit(p,root/name,**opts)
def box(size=(8,10,3.5),t=(0,0,0)):
    return trimesh.creation.box(extents=size).apply_translation(t)
def joined(*meshes):
    return trimesh.util.concatenate(meshes)
D={}
A=[[0,0,0],[2,0,0],[0,2,0]]
D['shared_edge']=case('shared_edge',[A,[[2,0,0],[0,0,0],[2,-1,0]]])
assert D['shared_edge']['cgal_pairs']==0 and D['shared_edge']['boundary_edges']==4
D['closed']=case('closed',box(),thickness=True)
assert D['closed']['single_closed_oriented_shell_check'] and D['closed']['cgal_pairs']==0
assert np.isclose(D['closed']['signed_volume_mm3'],280)
assert np.isclose(D['closed']['ray_scan']['inward']['area_weighted_quantiles_mm']['p50'],3.5,atol=.0001)
D['interpenetrating']=case('interpenetrating',joined(box(),box(t=(3.25,2,1))))
assert D['interpenetrating']['cgal_pairs']>0 and D['interpenetrating']['edge_connected_components']==2
assert D['interpenetrating']['boundary_edges']==0 and D['interpenetrating']['nonmanifold_edges']==0
D['separate']=case('separate',joined(box(),box(t=(0,0,3.6))),thickness=True)
assert D['separate']['cgal_pairs']==0 and D['separate']['edge_connected_components']==2
assert D['separate']['ray_scan']['outward']['flagged_faces']==4
assert np.isclose(D['separate']['ray_scan']['outward']['area_weighted_quantiles_mm']['p50'],.1,atol=1e-4)
D['corner']=case('corner',joined(box(),box(t=(8,10,3.5))))
assert D['corner']['nonmanifold_vertices']==1
D['line']=case('line',joined(box(),box(t=(8,10,0))))
assert D['line']['nonmanifold_edges']==1
D['coincident']=case('coincident',[A,A[::-1]])
assert D['coincident']['duplicate_excess_faces']==1
D['coplanar']=case('coplanar',[A,[[.5,.5,0],[1.,.5,0],[.5,1.,0]]])
assert D['coplanar']['pair_types']=={'coplanar_overlap':1}
D['sharedvertex']=case('sharedvertex',[A,[[0,0,0],[0,1,-1],[1,0,1]]])
assert D['sharedvertex']['cgal_pairs']==1
D['degenerate']=case('degenerate',[A,[[0,0,0],[1,0,0],[2,0,0]],[[.5,.5,-1],[.5,.5,1],[.75,.5,1]]])
assert D['degenerate']['degenerate_faces']==1 and D['degenerate']['cgal_pairs']==1
with (root/'degenerate'/'pairs.csv').open(encoding='utf-8-sig') as f:row=next(csv.DictReader(f))
assert row['face_a0']=='0' and row['face_b0']=='2'
assert np.isclose(float(row['witness_x']),.5625) and np.isclose(float(row['witness_y']),.5)
B=np.array(box().triangles);B[3]=B[3,::-1]
D['reversed']=case('reversed',B)
assert D['reversed']['winding_conflicts']==3
Z=np.array([A,[[.5,.5,-1],[.5,.5,1],[.75,.5,1]]])
arr=np.vstack([Z+[i*4,0,0] for i in range(1100)])
D['many']=case('many',arr)
assert D['many']['cgal_pairs']==1100
# Geometrically folded yet closed and topologically manifold octahedron.
V=np.array([[1,0,0],[0,1,0],[-1,0,0],[0,-1,0],[.4,.35,-1.2],[0,0,-1.]],float)
F=np.array([[i,(i+1)%4,4] for i in range(4)]+[[(i+1)%4,i,5] for i in range(4)],np.int64)
D['folded']=case('folded',V[F])
assert D['folded']['cgal_pairs']==3 and D['folded']['edge_connected_components']==1
assert sum(D['folded'][k] for k in ('nonmanifold_edges','nonmanifold_vertices','winding_conflicts','boundary_edges'))==0
overlay=trimesh.load_mesh(root/'folded'/'bad_faces.ply',process=False)
assert len(overlay.faces)==D['folded']['bad_faces']
ascii_file=root/'ascii.stl'
ascii_file.write_text(trimesh.exchange.stl.export_stl_ascii(box()))
D['ascii']=audit(ascii_file,root/'ascii')
assert D['ascii']['format']=='ascii' and D['ascii']['single_closed_oriented_shell_check']
if '--million' in sys.argv:
    torus=trimesh.creation.torus(major_radius=110.,minor_radius=1.75,major_sections=2000,minor_sections=250)
    D['million']=case('million',torus,thickness=True)
    assert D['million']['faces']==1000000 and D['million']['single_closed_oriented_shell_check']
    assert np.isclose(D['million']['ray_scan']['inward']['area_weighted_quantiles_mm']['p50'],3.5,atol=.003)
    print('million sec',D['million']['seconds'])
if '--stress' in sys.argv:
    B=trimesh.creation.icosphere(subdivisions=7,radius=110.)
    D['stress']=case('stress',B,thickness=True)
    assert D['stress']['single_closed_oriented_shell_check'] and D['stress']['cgal_pairs']==0
    print('stress sec',D['stress']['seconds'])
dump(root/'tests_passed.json',D)
print(len(D),'tests PASS',root)
