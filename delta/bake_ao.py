"""Cache soft vertex occlusion for the standalone browser comparison. No mesh edits."""
from pathlib import Path
import gzip, numpy as np, json, igl, hashlib
from embreex.rtcore_scene import EmbreeScene
from embreex.mesh_construction import TriangleMesh
D=Path(__file__).resolve().parent
assets=D.parent/'atlas/site/print/models'
def bake(data,samples=56):
    _,nv,nf,_=np.frombuffer(data,dtype='<u4',count=4)
    pts=np.frombuffer(data,dtype='<f4',count=nv*3,offset=16).reshape(-1,3).copy()
    ind=np.frombuffer(data,dtype='<i4',offset=16+12*nv).reshape(-1,3).copy()
    normals=np.ascontiguousarray(igl.per_vertex_normals(pts.astype('f8'),ind.astype('int64')),dtype='f4')
    scene=EmbreeScene();mesh=TriangleMesh(scene,pts,ind)
    q=pts+normals*.07
    occluded=np.zeros(len(pts)); denom=np.zeros(len(pts))
    for k in range(samples):
        z=(k+.5)/samples*2-1;r=np.sqrt(1-z*z)
        d=np.array([np.sin(k*2.39996323)*r,np.cos(k*2.39996323)*r,z],np.float32)
        cosine=normals@d; sel=np.flatnonzero(cosine>0)
        rays=np.empty((len(sel),3),np.float32);rays[:]=d
        hit=scene.run(q[sel],rays,output=True)
        local=np.exp(-np.minimum(abs(hit['tfar']),500.)/15)
        occluded[sel]+=cosine[sel]*(hit['primID']>=0)*(.4+.6*local)
        denom[sel]+=cosine[sel]
    return np.rint(np.clip(1-occluded/np.maximum(denom,.0001),0,1)*255).astype('u1').tobytes()
if __name__=='__main__':
    cache=D/'shade';cache.mkdir(exist_ok=True)
    for name,info in json.loads((D/'mesh_checks.json').read_text()).items():
        path=cache/(info['modelHash']+'.gz')
        if path.exists():continue
        blob=(assets/(info['verifiedModel']+'.bin')).read_bytes()
        assert hashlib.sha256(blob).hexdigest()==info['modelHash']
        path.write_bytes(gzip.compress(bake(gzip.decompress(blob)),mtime=0))
        print(name,path.stat().st_size,flush=True)
