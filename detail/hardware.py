"""Photo-derived visualization only. No strength, clearance or mechanism claims.
Coordinates *mm* relative to midpoint of screw axes on outer plastic face.
x runs towards the two peripheral marks, y into the bowl, z out of plastic.
Call build(pitch=20.25, wall=3.5, key_angle=-20) -> dict[str, Trimesh].
located(side='A' or 'B') places meshes in 214–218 turntable coordinates (mm).
Standalone .glb outputs use metres. trimesh, manifold3d, shapely and mapbox_earcut required."""
import json, math
from pathlib import Path
import numpy as np
import trimesh as tm
from shapely import box, union_all

BASE=Path(__file__).resolve().parent
PALETTE={
'chrome':([196,204,213,255],.76,.26),
'brushed':([161,172,180,255],.63,.35),
'steel':([112,123,132,255],.73,.37),
'washer':([153,162,170,255],.68,.31),
'nickel':([203,201,189,255],.67,.29),
'brass':([205,141,68,255],.71,.31),
'dark':([31,34,40,255],.31,.53),
'bronze':([99,59,30,255],.65,.4)}
def tint(mesh,m,name):
    rgba,metal,rough=PALETTE[m]
    spec=tm.visual.material.PBRMaterial(name=m,baseColorFactor=rgba,metallicFactor=metal,roughnessFactor=rough,doubleSided=False)
    mesh.visual=tm.visual.TextureVisuals(material=spec)
    mesh.metadata.update(part=name,finish=m,units='mm',rgba=rgba)
    return mesh

def block(x,y,z,a,b,c):
    return tm.creation.box(extents=[a,b,c]).apply_translation([x,y,z])
def cylinder(r,z0,z1,x=0,y=0,n=48):
    return tm.creation.cylinder(radius=r,height=z1-z0,sections=n).apply_translation([x,y,(z0+z1)/2])
def turn(profile,x=0,y=0,n=52):
    m=tm.creation.revolve(profile,sections=n)
    if m.volume<0:m.invert()
    return m.apply_translation([x,y,0])
def ring(x,y,ri,ro,z0,z1,c=.06,n=52):
    return turn([(ri,z0),(ro-c,z0),(ro,z0+c),(ro,z1-c),(ro-c,z1),(ri,z1),(ri,z0)],x,y,n)
def cut(base,*features):
    return tm.boolean.difference([base,*features],engine='manifold')
def extrusion(shape,z0,z1):
    return tm.creation.extrude_polygon(shape,z1-z0,engine='earcut').apply_translation([0,0,z0])
def rounded(x,y,w,h,r):
    return box(x-w/2+r,y-h/2+r,x+w/2-r,y+h/2-r).buffer(r,quad_segs=8)
def bevelbox(width,y0,y1,z0,z1,r0,r1,bevel=.16,n=9):
    """Rounded plate with independent front/rear radii and turned edge highlights."""
    assert min(r0,r1)>bevel and z1-z0>2*bevel
    rings=[]
    for z,pad in [(z0,bevel),(z0+.3*bevel,.29*bevel),(z0+bevel,0),(z1-bevel,0),(z1-.3*bevel,.29*bevel),(z1,bevel)]:
        corners=[(width/2-r0,y0+r0,r0),(width/2-r1,y1-r1,r1),(-width/2+r1,y1-r1,r1),(-width/2+r0,y0+r0,r0)]
        vertices=[]
        for k,(x,y,r) in enumerate(corners):
            for a in np.linspace((k-1)*np.pi/2,k*np.pi/2,n):
                vertices.append([x+(r-pad)*np.cos(a),y+(r-pad)*np.sin(a),z])
        rings.append(vertices)
    count=4*n
    v=np.vstack(rings).tolist()
    bottom=len(v);top=bottom+1
    v+=[[0,(y0+y1)/2,z0],[0,(y0+y1)/2,z1]]
    faces=[]
    for i in range(count):
        j=(i+1)%count
        faces.append([j,i,bottom])
        end=count*(len(rings)-1)
        faces.append([end+i,end+j,top])
        for k in range(len(rings)-1):
            a,b=k*count+i,k*count+j
            faces.extend([[a,b,b+count],[a,b+count,a+count]])
    m=tm.Trimesh(vertices=v,faces=faces)
    assert m.is_volume
    return m

def build(pitch=20.25,wall=3.5,key_angle=-20.,shaft_d=2.0):
    """Parts intentionally separate. Mount only after drilling from real hardware.
    The hidden shafts, recesses, stack-up and folds are inferred. Not cut tools."""
    if not (18<=pitch<=21 and 1.5<=wall<=7 and 1.4<=shaft_d<=2.25):
        raise ValueError('Parameters outside this approximate assembly')
    parts={}
    def add(name,mesh,finish):
        assert mesh.is_volume and mesh.is_watertight and np.isfinite(mesh.vertices).all(),name
        parts[name]=tint(mesh,finish,name)
    r=shaft_d/2
    # 13–24 and 214–217: plate, corner radius, posterior window, lip and screw axes.
    base=bevelbox(26.3,-6.35,16.98,.02,2.21,.45,3.6,.19)
    window=extrusion(rounded(0,8.45,10.32,8.12,.45),-1,3.3)
    mouth=extrusion(rounded(0,-6.5,11.43,3.35,.35),-1,3.3)
    bores=[cylinder(r+.21,-1,3.5,x) for x in [-pitch/2,pitch/2]]
    add('01_carrier',cut(base,window,mouth,*bores),'chrome')
    # Cover and bottom arch. Visible silhouette follows 18–19 and 43–48.
    # The concealed spring is represented only by a dark contact strip.
    hood=bevelbox(12.0,-6.12,8.24,2.23,7.69,.63,1.22,.23)
    inside=extrusion(rounded(0,1.05,10.90,13.18,.75),1.5,7.13)
    arch=tm.creation.cylinder(radius=5.0,height=1.7,sections=84)
    arch.apply_transform(tm.transformations.rotation_matrix(np.pi/2,[1,0,0])).apply_translation([0,-6.02,-1.56])
    button_hole=union_all([__import__('shapely').Point(0,.48).buffer(3.06,quad_segs=18),__import__('shapely').Point(0,3.36).buffer(1.18)])
    add('02_folded_cover',cut(hood,inside,arch,extrusion(button_hole,6.81,8.46)),'brushed')
    add('03_hidden_contact',bevelbox(10.56,-5.41,6.27,2.57,2.91,.5,.46,.09),'dark')
    add('04_boss_collar',ring(0,.48,2.66,3.18,6.89,7.12,.05),'steel')
    brass=turn([(0,6.83),(2.63,6.83),(2.63,7.63),(2.88,7.72),(2.88,8.23),(2.75,8.4),(2.54,8.49),(0,8.49)])
    slot=extrusion(rounded(-.74,0,5.92,1.25,.11),7.41,9.22)
    rz=tm.transformations.rotation_matrix(np.radians(key_angle),[0,0,1])
    add('05_slotted_key',cut(brass,slot).apply_transform(rz).apply_translation([0,.48,0]),'brass')
    add('06_key_shadow',extrusion(rounded(-.28,0,4.39,1.22,.12),7.411,7.437).apply_transform(rz).apply_translation([0,.48,0]),'bronze')
    for k,(label,x,angle) in enumerate([('minus',-pitch/2,-13.),('plus',pitch/2,18.)]):
        def sub(name,m,finish):add(f'{label}_{name}',m,finish)
        # Coaxial fastener stack. No hidden thread is inferred.
        shaft=turn([(0,-wall-.30),(r,-wall-.30),(r,5.47),(r-.11,5.61),(0,5.61)],x)
        sub('shaft',shaft,'nickel')
        sub('outer_washer',ring(x,0,r+.06,2.38,2.215,2.54,.07),'washer')
        nut=turn([(r+.08,2.55),(1.91,2.55),(2.37,2.82),(2.37,3.87),(2.12,4.14),(r+.08,4.14),(r+.08,2.55)],x,0,6)
        nut.apply_transform(tm.transformations.rotation_matrix(np.radians(angle),[0,0,1],[x,0,0]))
        sub('nut',nut,'chrome')
        sub('locking_collar',ring(x,0,r+.06,1.94,4.145,5.03,.20),'steel')
        sub('locking_top',ring(x,0,r+.02,1.55,5.04,5.28,.08),'dark')
        sub('inside_washer',ring(x,0,r+.06,2.38,-wall-.29,-wall,.07),'washer')
        z=-wall
        screw=turn([(0,z-1.56),(.95,z-1.54),(1.27,z-1.48),(1.57,z-1.34),(1.84,z-1.09),(1.97,z-.76),(1.97,z-.45),(1.8,z-.30),(0,z-.30)])
        cross=union_all([box(-1.22,-.315,1.22,.315),box(-.315,-1.22,.315,1.22)]).buffer(.07).buffer(-.07)
        screw=cut(screw,extrusion(cross,z-1.94,z-.91))
        sub('inside_phillips',screw.apply_transform(tm.transformations.rotation_matrix(np.radians(angle-8),[0,0,1])).apply_translation([x,0,0]),'nickel')
    return parts
def pose(side):
    p=json.loads((BASE/'local'/'pose.json').read_text(encoding='utf8'))[side]
    H=np.eye(4)
    H[:3,:3]=np.asarray(p['xyz_columns']);H[:3,3]=p['origin']
    return H
def located(side='A',pitch=None,wall=3.5,key_angle=None,shaft_d=2.0):
    H=pose(side)
    if pitch is None:pitch={'A':20.14,'B':20.46}[side]
    if key_angle is None:key_angle={'A':-22.,'B':-33.}[side]
    return {side+'_'+k:m.apply_transform(H) for k,m in build(pitch,wall,key_angle,shaft_d).items()}
def write_glb(parts,path):
    scene=tm.Scene()
    for name,m in parts.items():
        u=m.copy().apply_scale(.001)
        u.metadata['units']='m'
        scene.add_geometry(u,node_name=name,geom_name=name)
    path=Path(path);path.write_bytes(scene.export(file_type='glb'))
    check=tm.load(path,force='scene')
    assert len(check.geometry)==len(parts)
    stats=dict(parts=len(parts),triangles=sum(len(m.faces) for m in parts.values()),reloaded_bounds_mm=(check.bounds*1000).round(4).tolist(),all_volumes=all(m.is_volume for m in check.geometry.values()),all_watertight=all(m.is_watertight for m in check.geometry.values()))
    return stats
if __name__=='__main__':
    folder=BASE/'hardware';folder.mkdir(exist_ok=True)
    local=build()
    assembly={**located('A'),**located('B')}
    result={'prototype':write_glb(local,folder/'lock_reference.glb'),'both_in_pose':write_glb(assembly,folder/'locks_AB.glb')}
    print(result)
    (folder/'geometry_checks.json').write_text(json.dumps(result,indent=2),encoding='utf8')
