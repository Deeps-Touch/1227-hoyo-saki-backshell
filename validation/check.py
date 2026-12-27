"""Read-only STL quality checks with face ids in original STL file order."""
from pathlib import Path
import os,sys,struct,json,csv,time,re,argparse,hashlib
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE/'libs'),str(HERE.parent/'libs'),str(HERE.parent.parent/'Tavern1227'/'libs')]
for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'): os.environ[k]='1'
import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import connected_components
import igl,igl.copyleft.cgal as cgal
from shapely.geometry import Polygon
BIN=np.dtype([('normal','<f4',3),('v','<f4',(3,3)),('attr','<u2')])
def write_table(dest,header,rows):
    with dest.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f);w.writerow(header);w.writerows(rows)
def labels(*names):
    return [f'{s}_{c}' for s in names for c in 'xyz']
def compact(a):
    return json.dumps(np.asarray(a).tolist(),separators=(',',':'))
def dump(dest,data):
    dest.write_text(json.dumps(data,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf-8')
def stl_read(src):
    with src.open('rb') as f:
        header=f.read(84)
        if len(header)<84:raise ValueError('STL is too short')
        n=struct.unpack_from('<I',header,80)[0]
        if src.stat().st_size==84+50*n:
            raw=np.fromfile(f,dtype=BIN,count=n)
            tri=np.ascontiguousarray(raw['v'])
            kind='binary'
        else:
            f.seek(0)
            text=f.read()
            if not text.lstrip(b'\xef\xbb\xbf \r\n\t').lower().startswith(b'solid'):
                raise ValueError('Inconsistent binary STL record count or unsupported file.')
            vv=re.findall(rb'(?im)^\s*vertex\s+([^\s]+)\s+([^\s]+)\s+([^\s]+)',text)
            tri=np.asarray(vv,np.float64).reshape(-1,3,3)
            kind='ascii'
    if not tri.size or not np.isfinite(tri).all():raise ValueError('STL has no valid finite triangles.')
    tri[tri==0]=0 # canonicalise negative zero; do not merge approximately equal coordinates
    pts=tri.reshape(-1,3)
    _,idx,inv=np.unique(pts.view(np.dtype((np.void,3*pts.dtype.itemsize))).ravel(),return_index=True,return_inverse=True)
    return np.asarray(pts[idx],np.float64),inv.reshape(-1,3).astype('int64',copy=False),kind
def normals_area(V,F):
    n=np.cross(V[F[:,1]]-V[F[:,0]],V[F[:,2]]-V[F[:,0]])
    ln=np.sqrt(np.einsum('ij,ij->i',n,n))
    n/=np.where(ln==0.,1.,ln)[:,None]
    return n,ln*.5
def flat_keys(arr):
    a=np.ascontiguousarray(arr)
    return a.view(np.dtype((np.void,a.shape[1]*a.dtype.itemsize))).ravel()
def classify(T,U):
    # Pair verdict always comes from CGAL. Intersection coordinates are double-precision diagnostics.
    hit,cop,p,q=igl.tri_tri_intersection_test_3d(*(z.reshape(1,3) for z in np.vstack((T,U))))
    if not hit:return 'cgal_pair_no_float_segment',np.empty((0,3)),0.
    if not cop:
        p=p.ravel();q=q.ravel();L=np.linalg.norm(q-p)
        if L<1e-9:return 'touch_point',p[None],0.
        def on_edge(mid,tri):
            edge=np.roll(tri,-1,axis=0)-tri
            d=np.linalg.norm(np.cross(edge,mid-tri),axis=1)/np.linalg.norm(edge,axis=1)
            return np.min(d)<1e-8
        mid=(p+q)*.5
        tag='edge_contact' if on_edge(mid,T) or on_edge(mid,U) else 'cross_segment'
        return tag,np.stack((p,q)),0.
    n=np.cross(T[1]-T[0],T[2]-T[0]); drop=int(np.argmax(np.abs(n)))
    keep=[j for j in range(3) if j!=drop]
    poly=Polygon(T[:,keep]).intersection(Polygon(U[:,keep]))
    if poly.is_empty:return 'coplanar_no_float_segment',np.empty((0,3)),0.
    pts=np.asarray(poly.exterior.coords)[:-1] if poly.geom_type=='Polygon' else np.asarray(poly.coords)
    xyz=np.zeros((len(pts),3));xyz[:,keep]=pts
    xyz[:,drop]=T[0,drop]-(pts-T[0,keep])@n[keep]/n[drop]
    area=float(poly.area*np.linalg.norm(n)/abs(n[drop]))
    kind='coplanar_overlap' if area>0 else 'coplanar_touch' if len(pts)>1 else 'touch_point'
    return kind,xyz,area
def analyze_pairs(V,F,ids,dest,bad):
    if len(ids)>1:
        pairs=cgal.remesh_self_intersections(V,np.ascontiguousarray(F[ids]),detect_only=True,first_only=False,cutoff=1000)[2]
        pairs=np.unique(np.sort(ids[pairs.reshape(-1,2)],axis=1),axis=0)
    else:pairs=np.empty((0,2),'int64')
    bad[pairs.ravel()]|=1
    kinds={}
    def rows():
        for ia,ib in pairs:
            T=V[F[ia]];U=V[F[ib]]
            try:kind,pts,area=classify(T,U)
            except Exception:kind,pts,area='cgal_pair_witness_unavailable',np.empty((0,3)),0.
            kinds[kind]=kinds.get(kind,0)+1
            anchor=pts.mean(0).tolist() if len(pts) else ['','','']
            numshared=len(set(F[ia])&set(F[ib]))
            yield [ia,ib,ia+1,ib+1,kind,numshared,*anchor,area,compact(pts),*T.ravel(),*U.ravel()]
    write_table(dest/'pairs.csv',['face_a0','face_b0','face_a1','face_b1','kind','shared_vertices',*labels('witness'),'overlap_area_mm2','segment_or_polygon_xyz',*labels('a0','a1','a2','b0','b1','b2')],rows())
    return dict(cgal_pairs=int(len(pairs)),cgal_faces=int(np.count_nonzero(bad&1)),pair_types=kinds)
def edge_checks(V,F,ids,normals,areas,dest,bad):
    # Form directed face edges without changing input winding.
    sub=F[ids]
    a=sub.ravel();b=np.roll(sub,-1,axis=1).ravel()
    E=np.minimum(a,b)*len(V)+np.maximum(a,b)
    order=np.argsort(E,kind='stable')
    keys=E[order];del E
    same=keys[1:]==keys[:-1]
    pos=np.r_[0,np.flatnonzero(~same)+1,len(keys)]
    num=np.diff(pos);start=pos[:-1]
    direction=(a<b)[order]
    two=np.flatnonzero(num==2)
    mismatch=(direction[start[two]]==direction[start[two]+1])
    conflicts=two[mismatch]
    edge_type=np.zeros(len(num),'uint8')
    edge_type[num==1]=2;edge_type[num>2]=4;edge_type[conflicts]=8
    exceptional=np.flatnonzero(edge_type)
    def edge_rows():
        for i in exceptional:
            lo,hi=divmod(int(keys[start[i]]),len(V))
            fids=ids[order[start[i]:pos[i+1]]//3]
            bad[fids]|=edge_type[i]
            kind={2:'boundary',4:'nonmanifold',8:'same_winding'}[int(edge_type[i])]
            yield [kind,num[i],compact(fids),*V[lo],*V[hi]]
    write_table(dest/'edge_issues.csv',['kind','incidents','face_ids0',*labels('a','b')],edge_rows())
    # Consecutive incident faces connect each edge's full fan. Isolated components touching at
    # a vertex are deliberately kept separate.
    q=np.flatnonzero(same)
    aa=order[q]//3;bb=order[q+1]//3
    G=csr_matrix((np.ones(len(aa),'uint8'),(aa,bb)),shape=(len(sub),len(sub)))
    nc,lab=connected_components(G,directed=False)
    del G,aa,bb,q,a,b,keys,same,order,direction
    counts=np.bincount(lab)
    area=np.bincount(lab,weights=areas[ids])
    vol=np.bincount(lab,weights=np.einsum('ij,ij->i',V[sub[:,0]]-V.mean(axis=0),normals[ids])*areas[ids]/3)
    first=np.full(nc,len(F),'int64');np.minimum.at(first,lab,ids)
    ll=np.full((nc,3),np.inf);hh=-ll.copy()
    for i in range(3):
        arr=V[sub[:,i]]
        np.minimum.at(ll,lab,arr);np.maximum.at(hh,lab,arr)
    write_table(dest/'components.csv',['component0','first_face0','faces','area_mm2','signed_volume_mm3',*labels('min','max')],
                ([i,first[i],counts[i],area[i],vol[i],*ll[i],*hh[i]] for i in range(nc)))
    return dict(edges=int(len(num)),boundary_edges=int(np.count_nonzero(num==1)),nonmanifold_edges=int(np.count_nonzero(num>2)),
                winding_conflicts=int(len(conflicts)),edge_connected_components=int(nc),signed_volume_mm3=float(vol.sum()),
                nonpositive_components=int(np.count_nonzero(vol<=0)),largest_component_faces=int(counts.max()),surface_mm2=float(area.sum()),
                euler_characteristic=int(len(np.unique(sub))-len(num)+len(sub)))
def vertex_checks(V,F,ids,dest,bad):
    # libigl may mark unused ids invalid; restrict the result to vertices actually present.
    flags=igl.is_vertex_manifold(np.ascontiguousarray(F[ids])).ravel()
    present=np.unique(F[ids])
    issues=present[~flags[present]]
    def vertex_rows():
        if len(issues):
            sel=np.zeros(len(V),bool);sel[issues]=True
            local,corner=np.nonzero(sel[F[ids]])
            vv=F[ids[local],corner]
            sort=np.argsort(vv);vv=vv[sort];face=ids[local[sort]]
            bad[face]|=16
            j=np.r_[0,np.flatnonzero(vv[1:]!=vv[:-1])+1,len(vv)]
            for x,y in zip(j[:-1],j[1:]):
                yield [int(vv[x]),*V[vv[x]],compact(face[x:y])]
    write_table(dest/'vertex_issues.csv',['unique_vertex0','x','y','z','face_ids0'],vertex_rows())
    return dict(nonmanifold_vertices=int(len(issues)))
def bad_faces(V,F,bad,dest):
    flags={1:'intersection',2:'boundary',4:'nonmanifold_edge',8:'winding',16:'nonmanifold_vertex',32:'duplicate',64:'degenerate'}
    sel=np.flatnonzero(bad)
    write_table(dest/'bad_faces.csv',['face0','face1','codes','type',*labels('center','p0','p1','p2')],
        ([i,i+1,bad[i],'+'.join(t for k,t in flags.items() if bad[i]&k),*V[F[i]].mean(0),*V[F[i]].ravel()] for i in sel))
    # A colored PLY of the faulty faces only; the CSV is authoritative for source ids.
    if not len(sel):return 0
    colors=np.tile(np.array([232,169,34],np.uint8),(len(sel),1))
    colors[bad[sel]&16!=0]=[155,101,219];colors[bad[sel]&4!=0]=[35,146,191]
    colors[bad[sel]&32!=0]=[192,62,179];colors[bad[sel]&1!=0]=[236,49,35]
    with (dest/'bad_faces.ply').open('wb') as f:
        f.write(('ply\nformat binary_little_endian 1.0\nelement vertex %d\nproperty double x\nproperty double y\nproperty double z\nproperty uchar red\nproperty uchar green\nproperty uchar blue\nelement face %d\nproperty list uchar int vertex_indices\nend_header\n'%(len(sel)*3,len(sel))).encode())
        q=np.empty(len(sel)*3,dtype=[('v','<f8',3),('c','u1',3)])
        q['v']=V[F[sel]].reshape(-1,3);q['c']=np.repeat(colors,3,axis=0);q.tofile(f)
        idx=np.empty(len(sel),dtype=[('n','u1'),('v','<i4',3)])
        idx['n']=3;idx['v']=np.arange(len(q)).reshape(-1,3);idx.tofile(f)
    return int(len(sel))
def ray_scan(V,F,ids,normals,area,dest,thin,gap,limit,save_field=True):
    """First hit along centroid normal, restricted to nonincident and opposed faces."""
    from embreex import rtcore_scene,mesh_construction
    origin=V.mean(0);V0=V-origin
    scene=rtcore_scene.EmbreeScene()
    mesh=mesh_construction.TriangleMesh(scene,np.asarray(V0,'float32'),np.asarray(F[ids],'int32'))
    eps=max(2e-5,float(np.max(np.abs(V0)))*2e-6)
    # Thresholds flag regions for inspection only. No claims about local minimum wall distance.
    cosine=-np.cos(np.deg2rad(35.))
    rows=[];data={}
    for name,direction,threshold in [('inward',-1.,thin),('outward',1.,gap)]:
        dist=np.full(len(F),np.nan,'float32')
        other=np.full(len(F),-1,'int32')
        ndot=np.full(len(F),np.nan,'float32')
        for first in range(0,len(ids),65000):
            fi=ids[first:first+65000]
            center=V0[F[fi]].mean(axis=1)
            ray=normals[fi]*direction
            h=scene.run(np.asarray(center+eps*ray,'float32'),np.asarray(ray,'float32'),output=1)
            valid=(h['primID']>=0)&(h['tfar']>0)&(h['tfar']<limit-eps)
            i=fi[valid];j=ids[h['primID'][valid]]
            cos=np.einsum('ij,ij->i',normals[i],normals[j])
            shared=(F[i,:,None]==F[j,None,:]).any(axis=(1,2))
            take=(cos<cosine)&~shared
            ix=i[take]
            dist[ix]=h['tfar'][valid][take]+eps
            other[ix]=j[take]
            ndot[ix]=cos[take]
        good=np.flatnonzero(np.isfinite(dist))
        flagged=np.flatnonzero(dist<threshold)
        if save_field:np.savez_compressed(dest/(name+'_field.npz'),distance_mm=dist,opposite_face0=other,normal_dot=ndot)
        def findings():
            for i in flagged[np.argsort(dist[flagged])]:
                p=V[F[i]].mean(axis=0);q=p+normals[i]*(direction*dist[i])
                yield [i,int(other[i]),i+1,int(other[i])+1,float(dist[i]),float(ndot[i]),*p,*q]
        write_table(dest/(name+'_flags.csv'),['face0','opposite_face0','face1','opposite_face1','distance_mm','normal_dot',*labels('center','hit')],findings())
        vals={}
        if len(good):
            order=good[np.argsort(dist[good])]
            cw=np.cumsum(area[order]);cw/=cw[-1]
            for quantile in (0,1,5,10,25,50,75,90,95,99,100):
                vals['p%02d'%quantile]=float(dist[order[np.searchsorted(cw,quantile/100)]])
        data[name]=dict(valid_faces=int(len(good)),area_coverage=float(area[good].sum()/area[ids].sum()),
                flagged_faces=int(len(flagged)),flagged_area_mm2=float(area[flagged].sum()),
                flag_below_mm=threshold,area_weighted_quantiles_mm=vals)
        if len(good):data[name]['min_face0']=int(order[0])
    return dict(ray_offset_mm=eps,max_distance_mm=limit,max_normal_deviation_deg=35.,**data)
def audit(src,dest,thickness=False,thin=2.5,gap=.25,limit=12.,save_field=True):
    t=time.perf_counter();src=Path(src);dest=Path(dest)
    if dest.exists() and any(dest.iterdir()):raise FileExistsError('Output must be empty. Select a new --out folder.')
    dest.mkdir(exist_ok=True,parents=True)
    V,F,fmt=stl_read(src)
    print(f'input {src.name} {len(F)} triangles, {len(V)} exact vertices',flush=True)
    with src.open('rb') as f: file_hash=hashlib.file_digest(f,'sha256').hexdigest()
    report=dict(file=src.name,sha256=file_hash,format=fmt,coordinate_unit_assumed='mm',face_ids='0 based in original STL order. face1 = face0 + 1.',
                vertices=len(V),faces=len(F),bounds_mm=np.array([V.min(0),V.max(0)]).tolist(),dimensions_mm=np.ptp(V,axis=0).tolist())
    normals,area=normals_area(V,F)
    bad=np.zeros(len(F),'uint8');bad[area==0]=64
    ids=np.flatnonzero(area>0)
    if not len(ids):raise ValueError('Every input triangle is degenerate.')
    keys=flat_keys(np.sort(F[ids],axis=1))
    _,first,inv=np.unique(keys,return_index=True,return_inverse=True)
    parent=ids[first[inv.ravel()]]
    repeat=ids!=parent
    duplicates=np.stack([parent[repeat],ids[repeat]],axis=1)
    bad[duplicates.ravel()]|=32
    write_table(dest/'duplicates.csv',['original_face0','duplicate_face0','same_winding',*labels('center','v0','v1','v2')],
            ([a,b,int(normals[a]@normals[b]>0),*V[F[a]].mean(0),*V[F[a]].ravel()] for a,b in duplicates))
    distinct=ids[~repeat]
    report.update(degenerate_faces=int(np.count_nonzero(area==0)),duplicate_excess_faces=len(duplicates),
                  tiny_positive_faces=int(np.count_nonzero((area>0)&(area<1e-8))),min_nondegenerate_area_mm2=float(area[ids].min()))
    del keys,first,inv,parent,repeat
    report.update(edge_checks(V,F,ids,normals,area,dest,bad))
    report.update(vertex_checks(V,F,distinct,dest,bad))
    report['topology_seconds']=round(time.perf_counter()-t,3)
    tp=time.perf_counter()
    report.update(analyze_pairs(V,F,distinct,dest,bad))
    report['cgal_and_pair_report_seconds']=round(time.perf_counter()-tp,3)
    report['bad_faces']=bad_faces(V,F,bad,dest)
    report['single_closed_oriented_shell_check']=bool(not report['bad_faces'] and report['edge_connected_components']==1 and report['signed_volume_mm3']>0)
    print(f"CGAL {report['cgal_pairs']} pairs, {report['bad_faces']} flagged faces, {report['edge_connected_components']} components",flush=True)
    if thickness:
        report['ray_scan']=ray_scan(V,F,distinct,normals,area,dest,thin,gap,limit,save_field)
        report['ray_scan']['geometry_pass']=report['single_closed_oriented_shell_check']
    report['seconds']=round(time.perf_counter()-t,3)
    dump(dest/'summary.json',report)
    return report
if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('stl',type=Path);a.add_argument('--out',type=Path)
    a.add_argument('--thickness',action='store_true');a.add_argument('--thin',type=float,default=2.5)
    a.add_argument('--gap',type=float,default=.25);a.add_argument('--limit',type=float,default=12.)
    a.add_argument('--no-field',action='store_true')
    x=a.parse_args()
    dest=x.out or HERE/'results'/(x.stl.stem+'_'+time.strftime('%Y%m%d_%H%M%S'))
    result=audit(x.stl,dest,x.thickness,x.thin,x.gap,x.limit,not x.no_field)
    print('Summary',dest/'summary.json')
    print(json.dumps(result,ensure_ascii=False,indent=2))
