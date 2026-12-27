"""Crown boss contour loft and flush interior tongue root. Input is the stock
loft cache, before the tongue and opening booleans. Millimetres, photo frame."""
import numpy as np
from scipy.ndimage import map_coordinates,gaussian_filter1d
from scipy.spatial import cKDTree
import igl.triangle as tri
from fittings import Skin,ShellWall,prep,loft,touch_edge,tongue,datums,vents,chart,back,insert,solid,stats,ramp,md
def profile(th,segments=320,bands=25):
    # Sample the already-registered boss field, maintaining hand-fitted asymmetry.
    # Intersections of the original level sets supply bevel rings. At each
    # angle the sampled top and foot are kept as full-height plateaus.
    origin=np.array([631.,290.])
    angle=np.arange(segments)*2*np.pi/segments
    rays=np.c_[np.cos(angle),np.sin(angle)]
    frac=np.linspace(.028,.972,bands)
    levels=ramp(frac)
    lo=np.zeros((bands,segments));hi=np.full_like(lo,83.)
    for _ in range(19):
        r=(hi+lo)/2
        points=origin+r[...,None]*rays
        val=map_coordinates(th.map[2],(2*points.reshape(-1,2)).T[::-1],order=1).reshape(r.shape)
        sel=val>levels[:,None]
        lo[sel]=r[sel];hi[~sel]=r[~sel]
    # Convolve the measured contour azimuthally rather than the face normals.
    r=gaussian_filter1d((hi+lo)*.5,segments*.008,axis=1,mode='wrap')
    r=np.vstack([r[0]+(r[0]-r[1])*.95,r,r[-1]-(r[-2]-r[-1])*.95])
    levels=np.r_[0.,levels,1.]
    assert np.all(np.diff(r,axis=0)<-.02)
    return origin+r[...,None]*rays,levels
def fair_root(V,n,count):
    # Translate the interior endpoint and its own three return rails together.
    # The physical tongue, its external shoulder and the other three rails
    # are left intact. Blend before the union so the tongue covers the joint.
    d,R,T=insert()
    h=d['parametric']['abcd'][3]
    w=d['width_mm']*.5
    xyz=(V[n:2*n]-T)@R
    x,y,z=xyz.T
    target=h*(1.-(x/w)**2)-3.5+.25*ramp(-y/4.)
    fade=ramp((y+7.)/5.)*ramp((w-.03-abs(x))/1.4)
    diff=np.maximum(target+.052-z,0.)*fade
    diff[(y>1.1)|(z<-7.)|(z>0.)]=0.
    V[n:2*n]+=diff[:,None]*R[:,2]
    for j in range(3,6):
        V[2*n+j*count:2*n+(j+1)*count]+=diff[-count:,None]*R[:,2]
    return dict(moved_vertices=int(np.sum(diff>0)),max_interior_displacement_mm=float(diff.max()))
def fair_crown(V,F,t,g,th):
    n=len(t)
    uv=chart(V[:n])*2+640
    area=(abs(uv[:,0]-631)<62.)&(abs(uv[:,1]-290)<47.)
    use=np.zeros(len(V),dtype=bool);use[n:2*n]=area
    select=use[F].all(axis=1)
    old=F[select].astype(int)-n
    # Reuse the entire existing boundary, including irregular sampling. No
    # edits to the outside, rim, vents, locks or surrounding shell triangles.
    pairs=np.vstack([old[:,[0,1]],old[:,[1,2]],old[:,[2,0]]])
    edges,num=np.unique(np.sort(pairs,axis=1),return_counts=True,axis=0)
    boundary=edges[num==1];border=np.unique(boundary)
    assert len(border)==len(boundary) and len(border)>20
    contour,levels=profile(th)
    mids=contour.reshape(-1,2)
    ni,nj=contour.shape[:2]
    inner=np.setdiff1d(np.unique(old),border)
    inner=inner[cKDTree(mids).query(uv[inner])[0]>1.1]
    anchor=np.r_[border,inner]
    points=np.vstack([uv[anchor],mids])
    key=np.arange(len(mids)).reshape(ni,nj)+len(anchor)
    loops=np.c_[key.ravel(),np.roll(key,-1,axis=1).ravel()]
    bounds=np.searchsorted(border,boundary)
    graph=np.vstack([bounds,loops])
    q,faces,*_=tri.triangulate(points,graph,np.empty((0,2)),flags='pQY')
    assert np.array_equal(q,points)
    # Preserve the 3D construction normals rather than pushing inward from a
    # fitted plane. Use the same underlying web and nominal thickness field.
    tt,aa=back((mids-640)*.5);outside=g.point(tt,aa);normal=g.normal(tt,aa)
    web,_,_=th.feature(outside)
    base=th.wall+(th.rib-th.wall)*web
    h=base+(th.boss-base)*np.repeat(levels,nj)
    sampled=outside-h[:,None]*normal
    idx=np.r_[anchor+n,np.arange(len(V),len(V)+len(sampled))]
    A=uv[old[0]]
    d=(A[1,0]-A[0,0])*(A[2,1]-A[0,1])-(A[1,1]-A[0,1])*(A[2,0]-A[0,0])
    if d<0:faces=faces[:,::-1]
    new=idx[faces]
    E=np.vstack([new[:,[0,1]],new[:,[1,2]],new[:,[2,0]]])
    ee,count=np.unique(np.sort(E,axis=1),return_counts=True,axis=0)
    assert np.array_equal(ee[count==1],boundary+n)
    # Compact only after preserving seam IDs.
    f=np.vstack([F[~select],new]).astype('i')
    v=np.vstack([V,sampled])
    V0,ix=np.unique(f,return_inverse=True)
    return v[V0],ix.reshape(-1,3),dict(original_triangles=int(len(old)),replaced_triangles=int(len(new)),contours=ni,azimuth_samples=nj,boss_mm=th.boss)
def smooth_loft(g,th,cache,count=1024):
    V,F,t,_,_=cache;V=V.copy()
    root=fair_root(V,len(t),count)
    v,f,patch=fair_crown(V,F,t,g,th)
    obj=solid(v,f)
    assert obj.status()==md.Error.NoError and obj.genus()==0
    return obj,dict(root=root,crown=patch)
def blank(config):
    """Return the pre-engraving v2.1 shell in the nameplate solver's axes."""
    g=touch_edge(prep(Skin.load(config['surface_dir']+'/model.npz')))
    th=ShellWall(g,**config['thickness'])
    th.map[1].fill(0)
    count=config['radial_samples']
    _,cache=loft(g,th,count,config['max_step_mm'])
    body,info=smooth_loft(g,th,cache,count)
    print('Crown and tongue',info,flush=True)
    body+=tongue()
    body-=datums()
    body-=vents(config['hole_table'],config['hole_scale'])
    assert body.genus()==69 and body.status()==md.Error.NoError
    stats(body,'blank')
    mesh=body.to_mesh64()
    return mesh.vert_properties[:,:3],mesh.tri_verts
