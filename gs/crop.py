"""Conservative display crop for isolated floating splats. No changes to original PLYs."""
from pack import *
import subprocess
def crop(p,src,radius,center,N,preview):
    config=json.loads((p/'coordinates.json').read_text())
    A=np.array(config['mm_from_train'])
    raw=p/src
    with raw.open('rb') as f:
        header=[]
        while True:
            line=f.readline();assert line and len(header)<500
            header.append(line)
            if line.strip()==b'end_header':break
        assert header[1].strip()==b'format binary_little_endian 1.0'
        fields=[l.split()[-1].decode() for l in header if l.startswith(b'property ')]
        assert fields[:3]==['x','y','z'] and 'opacity' in fields
        rows=np.fromfile(f,'<f4').reshape(-1,len(fields))
    assert len(rows)==N
    native=src==config['input']
    X=rows[:,:3].astype(float)
    if native:X=X@A[:3,:3].T+A[:3,3]
    dist=np.linalg.norm(X-center,axis=1)
    keep=dist<=radius
    if 1-keep.mean()>.012:
        raise ValueError('More than 1.2% of centers would be cropped. Verify center and radius before proceeding.')
    opacity=1/(1+np.exp(-np.clip(rows[:,fields.index('opacity')],-60,60)))
    hdr=[('element vertex %d\n'%np.count_nonzero(keep)).encode() if line.startswith(b'element vertex ') else line for line in header]
    new=raw.with_name(raw.stem+'_display.ply')
    with new.open('wb') as f:
        f.writelines(hdr);rows[keep].tofile(f)
    assert new.stat().st_size==sum(map(len,hdr))+np.count_nonzero(keep)*len(fields)*4
    report=dict(source=raw.name,output=new.name,total=N,retained=int(keep.sum()),removed=int((~keep).sum()),
        center_mm=list(center),radius_mm=radius,retained_max_radius_mm=float(dist[keep].max()),source_max_radius_mm=float(dist.max()),
        removed_max_opacity=float(opacity[~keep].max()) if (~keep).any() else None,
        note='Display crop only. Original checkpoint and held-out scores unchanged. No surface or dimensional accuracy inferred.')
    dump(new.with_suffix('.json'),report)
    print(new.name,'removed',report['removed'],'retained',report['retained'])
    if preview and native:
        B=np.linalg.inv(A)
        def tr(v):return (B[:3,:3]@np.array(v)+B[:3,3]).tolist()
        keys=[]
        for i,deg in enumerate([0,95,185,260,360]):
            theta=np.deg2rad(deg)
            keys.append(dict(time=i,position=tr(center+[317*np.sin(theta),-317*np.cos(theta),130.]),look_at=tr(center+[0,0,-12.])))
        project=p/'display_angles.json'
        dump(project,dict(format='spirula-render',curve='spline',keyframes=keys))
        spirula=Path(os.environ.get('TAVERN_ROOT',str(here.parent.parent/'Tavern1227')))/'tools'/'spirula'/'spirula.exe'
        args=[str(spirula),'render',str(project),'--model',str(new),'--kind','frames','--size','896x896','--fps','1','-o',str(p/'display_angles'),'--cpu-threads','6','--lang','en','--overwrite']
        subprocess.run(args,check=True)
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('--run',default='pilot');a.add_argument('--radius',type=float,default=185.);a.add_argument('--center',type=float,nargs=3,default=[0.,0.,190.]);a.add_argument('--preview',action='store_true')
    args=a.parse_args()
    p=here/'runs'/args.run
    cfg=json.loads((p/'coordinates.json').read_text())
    for k in ['input','output']:
        if cfg.get(k):crop(p,cfg[k],args.radius,np.asarray(args.center),cfg['gaussians'],args.preview)
