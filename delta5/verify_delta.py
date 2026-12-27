"""Independent index/3MF and sampled brute-force triangle cross-check."""
import sys
sys.dont_write_bytecode=True
import re, zipfile, json, gzip, struct
from pathlib import Path
import numpy as np
from generate_delta import HERE, ROOT, MAPS, WEB, digest, json_out
import trimesh
from trimesh.triangles import closest_point

refs=json.loads((HERE/'mesh_checks.json').read_text())
summary=json.loads((MAPS/'summary.json').read_text())
parts=json.loads((WEB/'parts.json').read_text(encoding='utf-8-sig'))
meshes={}
checks={'count':len(summary),'mesh':{},'brute':{}}
assert len(summary)==56 and len(refs)==8
assert set(summary)=={a+'-'+b for a in refs for b in refs if a!=b}
for k,meta in refs.items():
    model=next((key for key,m in parts.items() if m['stl']==meta['stl']),None)
    verified={}
    assert model==meta['verifiedModel']
    if model:
        blob=(WEB/Path(parts[model]['url']).name).read_bytes()
        assert digest(blob)==parts[model]['hash']
        stream=gzip.decompress(blob)
        tag,n,nf,reserved=struct.unpack_from('<4sIII',stream)
        assert (tag,n,nf,reserved)==(b'KIG1',meta['n'],meta['faces'],0)
        p=np.frombuffer(stream,offset=16,count=n*3,dtype='<f4').reshape(-1,3)
        f=np.frombuffer(stream,offset=16+12*n,dtype='<u4').reshape(-1,3)
        assert digest(p.tobytes())==meta['xyz32'] and digest(f.tobytes())==meta['indices32']
        verified['web']=model
    if k in ('v18','v20','v21','v22'):
        with zipfile.ZipFile((ROOT/meta['src']).with_suffix('.3mf')) as z:
            xml=z.read('3D/3dmodel.model')
        assert b'unit="millimeter"' in xml and b'transform="1.0 0.0 0.0 0.0 1.0 0.0 0.0 0.0 1.0 0.0 0.0 0.0"' in xml
        vertices=np.asarray(re.findall(rb'<vertex x="([^"]+)" y="([^"]+)" z="([^"]+)"',xml),dtype='<f4')
        faces=np.asarray(re.findall(rb'<triangle v1="(\d+)" v2="(\d+)" v3="(\d+)"',xml),dtype='<u4')
        assert vertices.shape==(meta['n'],3) and faces.shape==(meta['faces'],3)
        p,idx=np.unique(vertices,axis=0,return_inverse=True)
        f=idx.ravel()[faces].astype('<u4')
        assert digest(p.tobytes())==meta['xyz32']
        assert digest(f.tobytes())==meta['indices32']
        verified['3mf']='all vertices and all faces'
    meshes[k]=(p.astype('f8'),f)
    checks['mesh'][k]=verified
    print(k,verified,flush=True)
for code,s in summary.items():
    a,b=code.split('-')
    blob=(MAPS/(code+'.bin')).read_bytes()
    assert digest(blob)==s['hash'] and len(blob)==s['bytes']
    weights=np.frombuffer(gzip.decompress(blob),dtype='<u2')*.001
    assert s['clipped']==0 and len(weights)==s['n']==len(meshes[b][0])
    assert abs(weights.max()-s['max'])<=.000500001
    assert abs(np.quantile(weights,.95)-s['p95'])<=.000500001
    if 'nonzero' in s:assert np.count_nonzero(weights)==s['nonzero']
    p,f=meshes[a]
    q=meshes[b][0][s['peakVertex']]
    d=np.inf
    for i in range(0,len(f),50000):
        triangles=p[f[i:i+50000]]
        points=closest_point(triangles,np.broadcast_to(q,(len(triangles),3)))
        d=min(d,np.linalg.norm(points-q,axis=1).min())
    assert abs(d-s['max'])<1e-6
    checks['brute'][code]=float(abs(d-s['max']))
print('All maps verified. Max peak residual mm',max(checks['brute'].values()),flush=True)
json_out(HERE/'verification.json',checks)
