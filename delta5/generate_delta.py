from pathlib import Path
import sys, json, struct, os, hashlib, gzip, time, argparse
from dataclasses import dataclass
import numpy as np
import igl

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
MAPS=HERE/'maps'
WEB=ROOT/'atlas/site/print/models'
SOURCES={'v12':'v1/back.stl','v14':'v1/light.stl','v16':'v2/back.stl','v17':'v2/light.stl','v18':'balanced/light.stl','v20':'v3final/back.stl','v21':'v3next/back.stl','v22':'v3rev/back.stl'}
digest=lambda b:hashlib.sha256(b).hexdigest()

def write(path,data):
    tmp=path.with_suffix(path.suffix+'.tmp')
    tmp.write_bytes(data)
    tmp.replace(path)

def json_out(path,obj):
    write(path,(json.dumps(obj,ensure_ascii=False,indent=2)+'\n').encode('utf8'))

@dataclass
class Mesh:
    p:np.ndarray
    f:np.ndarray
    area:np.ndarray
    info:dict

def load(key,parts):
    path=ROOT/SOURCES[key]
    raw=path.read_bytes()
    nf=struct.unpack_from('<I',raw,80)[0]
    if len(raw)!=84+50*nf:raise ValueError(f'Incomplete {path.name}')
    xyz=np.ndarray((nf,3,3),dtype='<f4',buffer=raw,offset=96,strides=(50,12,4)).reshape(-1,3)
    p,f=np.unique(xyz,return_inverse=True,axis=0)
    f=f.reshape(-1,3).astype('<u4')
    assert np.isfinite(p).all() and np.array_equal(xyz,p[f].reshape(-1,3))
    sha=digest(raw)
    info={'src':SOURCES[key],'stl':sha,'n':len(p),'faces':nf,'xyz32':digest(p.astype('<f4').tobytes()),'indices32':digest(f.tobytes())}
    for model,spec in parts.items():
        if spec['stl']!=sha:continue
        blob=(WEB/Path(spec['url']).name).read_bytes()
        assert digest(blob)==spec['hash']
        msg=gzip.decompress(blob)
        assert struct.unpack_from('<4sIII',msg)==(b'KIG1',len(p),nf,0)
        assert msg[16:16+12*len(p)]==p.astype('<f4').tobytes()
        assert msg[16+12*len(p):]==f.tobytes()
        info['verifiedModel']=model;info['modelHash']=spec['hash']
    assert 'verifiedModel' in info
    if key=='v21': assert info['verifiedModel']=='v4-back'
    if key=='v22': assert info['verifiedModel']=='v5-back'
    p=p.astype(np.float64);f=f.astype(np.int64)
    area=igl.doublearea(p,f)/2
    weight=np.bincount(f.ravel(),weights=np.repeat(area/3,3),minlength=len(p))
    assert np.isclose(area.sum(),weight.sum()) and weight.min()>0
    info['area_mm2']=float(weight.sum())
    print(key,len(p),'vertices',info.get('verifiedModel','no web binary yet'),flush=True)
    return Mesh(p,f,weight,info)

def quantile_weighted(d,weights):
    ix=np.argsort(d);cw=np.cumsum(weights[ix]);q=np.array([.50,.95])
    return d[ix[np.searchsorted(cw,cw[-1]*q)]]

def stats(d,B):
    med,p95=np.quantile(d,[.5,.95],method='linear')
    wm,w95=quantile_weighted(d,B.area)
    return dict(n=len(d),median=float(med),p95=float(p95),max=float(d.max()),mean=float(d.mean()),
                areaMedian=float(wm),areaP95=float(w95),areaMean=float(np.average(d,weights=B.area)),
                areaOver1mmPct=float(B.area[d>1].sum()/B.area.sum()*100),
                areaOver05mmPct=float(B.area[d>.5].sum()/B.area.sum()*100),
                peakVertex=int(np.argmax(d)),clipped=int((d>65.535).sum()))

def pair(tree,A,B,out):
    sq,idx,near=tree.squared_distance(A.p,A.f,B.p)
    assert np.isfinite(sq).all() and np.all(sq>=0) and np.all((idx>=0)&(idx<len(A.f)))
    d=np.sqrt(sq)
    assert np.max(np.abs(np.linalg.norm(near-B.p,axis=1)-d))<1e-7
    encoded=np.rint(np.clip(d*1000,0,65535)).astype('<u2')
    payload=gzip.compress(encoded.tobytes(),compresslevel=6,mtime=0)
    summary=stats(d,B)
    summary.update(bytes=len(payload),hash=digest(payload),nonzero=int(np.count_nonzero(encoded)))
    write(out,payload)
    r=np.frombuffer(gzip.decompress(out.read_bytes()),dtype='<u2')
    assert len(r)==len(B.p) and np.max(np.abs(r*.001-np.minimum(d,65.535)))<=.000500001
    return summary

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--rebuild',action='store_true',help='recompute all distances')
    args=parser.parse_args()
    t0=time.perf_counter()
    parts=json.loads((WEB/'parts.json').read_text(encoding='utf-8-sig'))
    MAPS.mkdir(exist_ok=True)
    meshes={k:load(k,parts) for k in SOURCES}
    current={k:m.info for k,m in meshes.items()}
    sf=MAPS/'summary.json';ref=HERE/'mesh_checks.json'
    old=json.loads(ref.read_text()) if ref.exists() else {}
    prior=json.loads(sf.read_text()) if sf.exists() else {}
    results={}
    for a,A in meshes.items():
        tree=None
        for b,B in meshes.items():
            if a==b:continue
            code=a+'-'+b
            out=MAPS/(code+'.bin')
            if (not args.rebuild and code in prior and out.exists() and
                all(old.get(k,{}).get('stl')==current[k]['stl'] for k in [a,b]) and
                digest(out.read_bytes())==prior[code]['hash']):
                results[code]=prior[code];continue
            t=time.perf_counter()
            if tree is None:
                tree=igl.AABB();tree.init(A.p,A.f)
            r=pair(tree,A,B,out);results[code]=r
            print(code,round(time.perf_counter()-t,2),'s',r['median'],r['p95'],r['max'],'mm',flush=True)
        del tree
    assert len(meshes)==8 and len(results)==56
    json_out(sf,results);json_out(ref,current)
    print(len(results),'maps done in',round(time.perf_counter()-t0,2),'s',flush=True)

if __name__=='__main__':main()
