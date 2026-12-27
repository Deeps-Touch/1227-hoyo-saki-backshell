"""Measure as-exported Splat Atlas STL or single-mesh 3MF, millimetres.

Use Python + numpy. Local inputs: sections.py, holes.json and the unrotated
reference STL used to establish a bed-to-seat transform. No JS logic imported.
"""
import argparse, hashlib, io, json, zipfile
import xml.etree.ElementTree as ET
from pathlib import Path
import numpy as np
from sections import section, values, load, D
DATA=json.loads((D/'holes.json').read_text(encoding='utf-8-sig'))

def read(path):
    """Return expanded triangles, optional 3MF settings, and raw 3MF indices."""
    buf=path.read_bytes()
    if path.suffix.lower()=='.stl':
        n=int.from_bytes(buf[80:84],'little')
        if len(buf)!=84+50*n or not n: raise ValueError('invalid binary STL')
        tri=np.ndarray((n,3,3),dtype='<f4',buffer=buf,offset=96,strides=(50,12,4))
        return np.array(tri,copy=True),{},None
    with zipfile.ZipFile(io.BytesIO(buf)) as z:
        member,=[k for k in z.namelist() if k.lower().endswith('.model')]
        xml=z.read(member)
    # Fast numeric decoding for the compact one-mesh XML written by the workbench.
    # Retain its actual XML header/build; reject unrecognised structures.
    v0=xml.index(b'<vertices>')+10
    v1=xml.index(b'</vertices>',v0)
    t0=xml.index(b'<triangles>')+11
    t1=xml.index(b'</triangles>',t0)
    root=ET.fromstring(xml[:v0]+xml[v1:t0]+xml[t1:])
    if root.get('unit','millimeter')!='millimeter': raise ValueError('3MF must use millimetres')
    obj,=root.findall('.//{*}object')
    item,=root.findall('.//{*}item')
    if item.get('objectid')!=obj.get('id'): raise ValueError('unresolved 3MF build')
    info=next((json.loads(q.text) for q in root.findall('{*}metadata') if q.get('name')=='atlas:Settings'),{})
    def array(d,tag,keys,dtype):
        n=d.count(tag)
        for k in [tag,*keys,b'/>',b'"']: d=d.replace(k,b' ')
        arr=np.fromstring(d,sep=' ',dtype=dtype)
        if not n or len(arr)!=n*3: raise ValueError('unsupported 3MF layout')
        return arr.reshape(n,3)
    v=array(xml[v0:v1],b'<vertex ',[b'x=',b'y=',b'z='],float)
    f=array(xml[t0:t1],b'<triangle ',[b'v1=',b'v2=',b'v3='],np.int64)
    if f.min()<0 or f.max()>=len(v): raise ValueError('3MF index out of range')
    if item.get('transform'):
        a=np.fromstring(item.get('transform'),sep=' ').reshape(4,3)
        v=v@a[:3]+a[3]
    return v[f],info,f

def topo(tri,f=None):
    def edgecheck(i):
        a=i.reshape(-1); b=i[:,[1,2,0]].reshape(-1)
        k=np.minimum(a,b).astype(np.int64)*(int(a.max())+1)+np.maximum(a,b)
        u,counts=np.unique(k,return_counts=True)
        bad=int(np.count_nonzero(counts!=2))
        return dict(edges=len(u),unpaired=bad,
                    orientationOK=not bad and np.array_equal(np.sort(k[a<b]),np.sort(k[a>b])))
    # STL has no indices. Weld only exactly identical float32 triples, no tolerance.
    p=tri.astype('<f4',order='C')+np.float32(0.0)
    v,i=np.unique(p.reshape(-1,3).view('V12').ravel(),return_inverse=True)
    result=edgecheck(i.reshape(-1,3))
    if f is not None: result['indexed3MF']=edgecheck(f)
    a,b,c=tri.transpose(1,0,2).astype(float)
    cross=np.cross(b-a,c-a)
    result.update(vertices=len(v),faces=len(tri),volumeCm3=float(np.sum(a*cross)/6000),
                  zeroArea=int(np.sum(np.sum(cross*cross,axis=1)==0)))
    result['ok']=bool(result['orientationOK'] and result['volumeCm3']>0 and not result['zeroArea']
                      and (f is None or result['indexed3MF']['orientationOK']))
    return result

def rotation(deg):
    x,y,z=np.deg2rad(deg)
    a,b,c=np.cos([x,y,z]); u,v,w=np.sin([x,y,z])
    return (np.array([[c,-w,0],[w,c,0],[0,0,1]]) @ np.array([[b,0,v],[0,1,0],[-v,0,b]])
            @ np.array([[1,0,0],[0,a,-u],[0,u,a]]))

def loops(s,scale):
    """Find every independent inner contour in lock seat. No requested hole centres used."""
    b=DATA['bounds']; X,Y=s[:,:,0]/scale,s[:,:,1]/scale
    use=(abs(X)<=b['xMax']+.003)&(Y>=b['yMin']-.003)&(Y<=b['yMax']+.003)
    if np.any(use.any(1)!=use.all(1)): raise ValueError('seat boundary crosses bore contour')
    seg=s[use.all(1),:,:2]
    if not len(seg): return []
    _,idx,count=np.unique(np.round(seg.reshape(-1,2),8),axis=0,return_inverse=True,return_counts=True)
    if np.any(count!=2): raise ValueError('non-closed section at seat')
    edge=idx.reshape(-1,2); nbr=[[] for _ in count]
    for i,(a,b) in enumerate(edge):
        nbr[a].append(i); nbr[b].append(i)
    out=[]; remain=set(range(len(edge)))
    while remain:
        fringe=[next(iter(remain))]; group=[]
        while fringe:
            i=fringe.pop()
            if i not in remain: continue
            remain.remove(i); group.append(i)
            for j in edge[i]: fringe.extend(nbr[j])
        pts=seg[group].reshape(-1,2); lo=pts.min(0); hi=pts.max(0)
        xy=(hi+lo)/2; L,W=hi-lo
        samples=np.vstack((pts,seg[group].mean(1)))
        x,y=abs(samples-xy).T
        profileResidual=float(np.max(abs(np.hypot(np.maximum(x-max(0,(L-W)/2),0),y)-W/2)))
        out.append(dict(x=xy[0],y=xy[1],length=L,width=W,profileResidual=profileResidual,
                        nSegments=len(group)))
    return sorted(out,key=lambda t:t['x'])

def seat(tri,H,s,R,pivot,target,tol):
    world=H[:,:3]; T=H[:,3]*s
    centre=(T@R.T)-pivot
    scope=np.all(abs(tri[:,0]-centre)<40*s,axis=1)
    local=(tri[scope]-centre)@(R@world)
    q=local[np.all(np.abs(local.mean(1)/s-[0,0,-1.75])<[25,23,10],axis=1)]
    if not len(q): raise ValueError('lock seat not found, verify placement and version')
    sec=section(q,2,DATA['z']*s)
    mid=loops(sec,s)
    other=[loops(section(q,2,-DATA['thickness']*d*s),s) for d in [.1,.9]]
    if not all(len(a)==len(mid) for a in other): raise ValueError('different bore count across thickness')
    def rim(x):
        e=values(sec,0,x,1)
        valid=e[(e<-5*s)&(e>-13*s)]
        if len(valid)!=1: raise ValueError('rim not found at x=%.6f, hits %s'%(x,e))
        return float(valid[0])
    out=dict(holes=mid,seatOriginBed=centre.tolist(),normalBed=(R@world[:,2]).tolist(),rimY=rim(0))
    if not mid:
        out['ok']=target is None
        return out
    if len(mid)!=2 or target is None: return dict(out,ok=False)
    err=[]
    for j,h in enumerate(mid):
        x,y,L,W=[h[k] for k in ('x','y','length','width')]
        xyz=T+world@np.array([x,y,0])
        h.update(rimAtCenter=y-rim(x),clearanceAtCenter=y-rim(x)-W/2,
                 originMm=xyz.tolist(),originBed=(xyz@R.T-pivot).tolist(),
                 midBed=((xyz+world[:,2]*DATA['z']*s)@R.T-pivot).tolist())
        delta=max(abs(level[j][k]-h[k]) for level in other for k in ('x','y','length','width'))
        h['maxDepthVariation']=delta
        # Vertical rays at the measured axes: the cut must penetrate both surfaces.
        zz=values(section(q,0,x),1,y,2)
        h['axisHits']=int(np.sum((zz>-4*s)&(zz<.5*s)))
        err.extend([abs(L-target['length']),abs(W-target['width']),abs(y-target['dy']),
                    abs(x-target['dx']-(j-.5)*target['pitch']),delta])
    out.update(pitch=mid[1]['x']-mid[0]['x'],dx=sum(k['x'] for k in mid)/2,
               dy=sum(k['y'] for k in mid)/2)
    out['edge']=out['dy']-out['rimY']
    err.extend(abs(out[key]-target[key]) for key in ('pitch','edge','dx','dy'))
    out['maxError']=max(err)
    out['ok']=bool(max(err)<=tol and all(h['axisHits']==0 and h['profileResidual']<.01*h['width'] for h in mid))
    return out

def verify(args):
    inputs=[(p,*read(p)) for p in args.files]
    if len(inputs)>2: raise ValueError('pass one file or a matching STL/3MF pair')
    s=args.cm/59
    deg=args.rotate or next((m['rotate'] for _,_,m,_ in inputs if 'rotate' in m),[0,0,0])
    R=rotation(deg)
    source=('balanced/light' if args.part=='balance' else ('v3next' if args.series=='v4' else args.series)+'/'+args.part)
    p,_,sha=load(source)
    w=p.reshape(-1,3)@R.T
    lo=w.min(0)*s; hi=w.max(0)*s
    pivot=(hi+lo)/2; pivot[2]=lo[2]
    if args.raw: pivot[:]=0
    del p,w
    scale=s if args.scaled else 1.
    L,W=args.size or np.array([5.4,2.6])*scale
    target={}
    for j,k in enumerate('AB'):
        E=DATA['series'][DATA['reference'][args.series]][k]['edge']
        pitch=(args.pitch[j] if args.pitch else DATA['sides'][k]['pitch']*scale)
        edge=(args.edge[j] if args.edge else E*scale)+args.dy[j]
        target[k]=(None if args.blank or args.part in ('mark','solid') else
                   dict(length=L,width=W,pitch=pitch,edge=edge,dx=args.dx[j],dy=edge-E*s))
    report=dict(unit='mm',targetCm=args.cm,scale=s,source=source,referenceSHA256=sha,rotate=deg,
                target=target,tolerance=args.tol,referenceBounds=[(lo-pivot).tolist(),(hi-pivot).tolist()],
                pivotScaled=pivot.tolist(),measurements=[])
    if len(inputs)==2:
        t,u=[x[1] for x in inputs]
        report['sameFaceOrderAndFloat32XYZ']=bool(t.shape==u.shape and np.array_equal(t.astype('f4'),u.astype('f4')))
        if t.shape==u.shape:
            report['maxOrderedCoordinateDifference']=float(np.max(abs(t-u)))
    for path,tri,meta,index in inputs:
        if not np.isfinite(tri).all(): raise ValueError('nonfinite coordinates')
        bd=np.array((tri.min((0,1)),tri.max((0,1))))
        rec=dict(file=path.name,sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                 bounds=bd.tolist(),extents=(bd[1]-bd[0]).tolist(),
                 boundsError=np.max(abs(bd-report['referenceBounds'])),topology=topo(tri,index))
        rec['metaOK']=True
        if meta:
            check={k:meta[k] for k in ('part','version','targetCm','rotate','scale','extents','unit') if k in meta}
            rec['metadata']=check
            rec['metaOK']=bool(check.get('unit','mm')=='mm' and abs(check.get('targetCm',args.cm)-args.cm)<1e-5
                and np.max(abs(np.array(check.get('rotate',deg))-deg))<1e-6
                and abs(check.get('scale',s)-s)<1e-6
                and np.max(abs(np.array(check.get('extents',rec['extents']))-rec['extents']))<args.tol)
        for k in 'AB':
            try:
                rec[k]=seat(tri,np.array(DATA['sides'][k]['matrix']),s,R,pivot,target[k],args.tol)
            except ValueError as ex:
                rec[k]=dict(ok=False,error=str(ex))
        rec['ok']=bool(rec['boundsError']<=args.tol and rec['metaOK'] and rec['topology']['ok']
                       and rec['A']['ok'] and rec['B']['ok'])
        report['measurements'].append(rec)
    report['ok']=all(x['ok'] for x in report['measurements']) and report.get('sameFaceOrderAndFloat32XYZ',True)
    return report

def main():
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('files',nargs='+',type=Path)
    a.add_argument('--series',choices=('v1','v2','v4'),default='v4')
    a.add_argument('--part',default='back',choices=('back','light','strip','solid','mark','balance'))
    a.add_argument('--cm',type=float,default=62.)
    a.add_argument('--rotate',nargs=3,metavar=('X','Y','Z'),type=float)
    a.add_argument('--raw',action='store_true',help='unplaced reference coordinates only')
    a.add_argument('--blank',action='store_true',help='expect no holes')
    a.add_argument('--scaled',action='store_true',help='expect proportional scaling of all unoverridden dimensions')
    a.add_argument('--size',nargs=2,type=float,metavar=('L','W'),help='finished overall length and width, mm')
    for key in ('edge','pitch','dx','dy'):
        a.add_argument('--'+key,nargs=2,type=float,metavar=('A','B'),default=[0.,0.] if key in ('dx','dy') else None)
    a.add_argument('--tol',type=float,default=.005,help='mm tolerance for model geometry, not printer tolerance')
    a.add_argument('--out',default='measurement.json')
    args=a.parse_args()
    out=(D/args.out).resolve()
    if out.parent!=D or out.suffix.lower()!='.json' or out.name in ('holes.json','holes_audit.json'):
        a.error('specify a report .json basename in this script directory')
    rep=verify(args)
    out.write_text(json.dumps(rep,ensure_ascii=False,allow_nan=False,indent=2),encoding='utf-8')
    for rec in rep['measurements']:
        print(rec['file'], 'OK' if rec['ok'] else 'FAIL','bounds err %.6f'%rec['boundsError'],
              'topology',rec['topology']['ok'],'meta',rec['metaOK'])
        for k in 'AB':
            t=rec[k]
            if 'pitch' not in t: print(k,t); continue
            print(k,'LxW',[(round(float(h['length']),5),round(float(h['width']),5)) for h in t['holes']],
                  'pitch %.6f edge %.6f dx %.6f dy %.6f max err %.6f'%(t['pitch'],t['edge'],t['dx'],t['dy'],t['maxError']))
    print('PASS' if rep['ok'] else 'FAIL','pair',rep.get('sameFaceOrderAndFloat32XYZ','n/a'),out.name)
    return 0 if rep['ok'] else 1
if __name__=='__main__': raise SystemExit(main())
