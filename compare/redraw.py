"""Regenerate charts from saved CSV edge samples and the matching STL and cameras.
Full precision slot, tongue and letter projections are generated anew. No serialized binary code is loaded."""
from compare import *
import gzip
def redraw(a):
    m=read(a.out/'results.json')
    for path,k in [(a.cams,'camera_sha256'),(a.stl,'model_sha256'),(a.clicks,'observations_sha256')]:
        if sha(path)!=m[k]:raise ValueError('Fingerprint mismatch for '+str(path))
    obs=read(a.clicks)
    cams={n:Camera(v) for n,v in read(a.cams).items() if n[:3] in ('214','215','216','217','218')}
    d={k:read(a.local/(k+'.json')) for k in ['pose','interior','tongue_fit']}
    s=Shell(a.stl)
    rows=features(s,obs,d,cams,derive_slots(s,d['pose'],m['z_tip_assumption_mm']))
    frame={}
    with gzip.open(a.out/'outline_samples.csv.gz','rt',encoding='utf8') as f:
        it=csv.reader(f);next(it)
        for n,x,y,flag,u,v,e,em in it:
            frame.setdefault(n,[[],[]])
            frame[n][0].append([float(x),float(y),float(u or x),float(v or y),float(e or 0),float(em or 0)])
            frame[n][1].append(flag)
    edges={}
    for n,(vals,flag) in frame.items():
        b=np.array(vals)
        pos=b[:,:2]
        scale=np.divide(b[:,5],b[:,4],out=np.full(len(b),.225),where=abs(b[:,4])>.002)
        edges[n]=dict(uv=pos,obs=b[:,2:4],flag=np.asarray(flag),scale=scale,signed=b[:,4],contour=pos,lo=pos.min(0),span=np.ptp(pos,axis=0))
    assert len(edges)==m['metrics']['all']['frames']
    finish(a,m,rows,edges)
if __name__=='__main__':redraw(parse())
