"""Optional QA overlays, built only after check.py. Colors and limits are diagnostic."""
from check import *
BANDS=[
    ('no valid opposite', [153,166,176]),
    ('below configured threshold',[203,48,60]),
    ('threshold to 3.2 mm',[243,163,57]),
    ('3.2 to 3.8 mm',[38,171,145]),
    ('3.8 to 5.0 mm',[43,132,202]),
    ('5.0 to 6.0 mm',[81,79,164]),
    ('6.0 mm and up',[129,67,144])]
def export_ply(dest,V,F,colors):
    with dest.open('wb') as f:
        f.write(('ply\nformat binary_little_endian 1.0\nelement vertex %d\nproperty float x\nproperty float y\nproperty float z\nproperty uchar red\nproperty uchar green\nproperty uchar blue\nelement face %d\nproperty list uchar int vertex_indices\nend_header\n'%(len(F)*3,len(F))).encode())
        for i in range(0,len(F),65536):
            X=F[i:i+65536];q=np.empty(len(X)*3,dtype=[('v','<f4',3),('rgb','u1',3)])
            q['v']=V[X].reshape(-1,3);q['rgb']=np.repeat(colors[i:i+65536],3,axis=0);q.tofile(f)
        for i in range(0,len(F),65536):
            n=min(65536,len(F)-i)
            q=np.empty(n,dtype=[('n','u1'),('v','<i4',3)])
            q['n']=3;q['v']=np.arange(3*i,3*(i+n)).reshape(-1,3);q.tofile(f)
def make(src,dest):
    summary=json.loads((dest/'summary.json').read_text(encoding='utf-8'))
    with src.open('rb') as f: digest=hashlib.file_digest(f,'sha256').hexdigest()
    if summary['sha256']!=digest:raise ValueError('Mismatch between STL and summary.json. Re-run check.py.')
    V,F,_=stl_read(src)
    _,area=normals_area(V,F)
    # The smallest internal angle has the shortest opposite edge.
    sq=np.empty((len(F),3))
    for j in range(3):
        edge=V[F[:,(j+1)%3]]-V[F[:,j]]
        sq[:,j]=np.einsum('ij,ij->i',edge,edge)
    sq.sort(axis=1)
    min_angle=np.degrees(np.arctan2(4*area,sq[:,1]+sq[:,2]-sq[:,0]))
    Q=np.sqrt(48.)*area/np.maximum(sq.sum(1),1e-20)
    warnings=np.flatnonzero((min_angle<.5)|(area<1e-8))
    write_table(dest/'shape_warnings.csv',['face0','face1','area_mm2','shortest_edge_mm','longest_edge_mm','minimum_angle_deg','quality_0_to_1',*labels('center','p0','p1','p2')],
        ([i,i+1,area[i],np.sqrt(sq[i,0]),np.sqrt(sq[i,2]),min_angle[i],Q[i],*V[F[i]].mean(0),*V[F[i]].ravel()] for i in warnings))
    res=dict(small_angle_or_tiny=int(len(warnings)),minimum_angle_deg=float(min_angle.min()),smallest_edge_mm=float(np.sqrt(sq[:,0].min())),
             minimum_shape_quality=float(Q.min()),shape_quality_p01=float(np.percentile(Q,1)),shape_quality_median=float(np.median(Q)))
    if (dest/'inward_field.npz').is_file():
        d=np.load(dest/'inward_field.npz')['distance_mm']
        threshold=summary['ray_scan']['inward']['flag_below_mm']
        # Default landmarks are project reference thicknesses. Preserve monotonic order for custom limits.
        edges=np.maximum.accumulate([threshold,3.2,3.8,5.,6.])
        bins=np.where(np.isfinite(d),1+np.searchsorted(edges,d,side='right'),0)
        colors=np.asarray([x[1] for x in BANDS],np.uint8)[bins]
        export_ply(dest/'thickness_view.ply',V,F,colors)
        legend=[]
        for j,(_,rgb) in enumerate(BANDS):
            count=int(np.count_nonzero(bins==j))
            legend.append(dict(rgb=rgb,bin=j,count=count,area_mm2=float(area[bins==j].sum()),
                               lower_inclusive_mm=None if j<2 else float(edges[j-2]),upper_exclusive_mm=None if j in (0,6) else float(edges[j-1])))
        res['bins']=legend
        res['note']='Gray has no valid first hit. Colors represent normal ray lengths, not guaranteed minimum thickness. No source mesh is changed.'
    dump(dest/'shape_and_colors.json',res)
    return res
if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('stl',type=Path);a.add_argument('report_dir',type=Path)
    args=a.parse_args()
    print(json.dumps(make(args.stl,args.report_dir),indent=2))
