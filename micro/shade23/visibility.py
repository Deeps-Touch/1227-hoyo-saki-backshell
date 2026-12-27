"""Offline, shell-only ambient visibility for an existing Hoyo display GLB.
No source files are written. Every output is located beside this script.
"""
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
import struct,json,hashlib,time,os,sys,argparse
os.environ['OPENBLAS_NUM_THREADS']='1'
os.environ['OMP_NUM_THREADS']='1'
import numpy as np
from embreex.rtcore_scene import EmbreeScene
from embreex.mesh_construction import TriangleMesh
HERE=Path(__file__).resolve().parent
SOURCE=HERE.parents[1]/'v3rev/views/back.glb'
def digest(data):return hashlib.sha256(data).hexdigest()
def read(p):
 b=p.read_bytes()
 magic,v,total,n,kind=struct.unpack('<4s4I',b[:20])
 assert magic==b'glTF' and v==2 and total==len(b) and kind==0x4e4f534a
 hdr=json.loads(b[20:20+n]);off=28+n;binary=bytearray(b[off:])
 assert len(hdr['meshes'])==len(hdr['nodes'])==1 and hdr['nodes'][0]['name']=='Shell'
 prim,=hdr['meshes'][0]['primitives']
 def data(i):
  a=hdr['accessors'][i];view=hdr['bufferViews'][a['bufferView']]
  assert 'byteStride' not in view
  dtype={5121:'u1',5123:'<u2',5125:'<u4',5126:'<f4'}[a['componentType']]
  k={'SCALAR':1,'VEC3':3,'VEC4':4}[a['type']]
  return np.ndarray((a['count'],k),dtype=dtype,buffer=binary,offset=view.get('byteOffset',0)+a.get('byteOffset',0))
 attrs=prim['attributes']
 x,n,c=[data(attrs[k]) for k in ['POSITION','NORMAL','COLOR_0']]
 f=data(prim['indices']).reshape(-1,3)
 assert c.shape==(len(x),4) and (c[:,3]==np.iinfo(c.dtype).max).all()
 return b[:20],hdr,binary,x,n,c,f
def block(fname,a,b,N):
 _,_,_,v,n,_,f=read(Path(fname))
 v=v*1000.;n=n[a:b];p=v[a:b]+n*.063
 scene=EmbreeScene();mesh=TriangleMesh(scene,v,f.astype('i'))
 idx=np.arange(N,dtype=np.float64)
 z=1.-2.*(idx+.5)/N
 phi=2*np.pi*(idx*.6180339887498949+.15)
 r=np.sqrt(1-z*z)
 dirs=np.column_stack((np.cos(phi)*r,np.sin(phi)*r,z)).astype('f')
 occ=np.zeros(len(n),'f');exposure=np.zeros(len(n),'f')
 # Positive cosine samples only. Match the original 21 mm attenuation length.
 for d in dirs:
  c=n@d; sel=np.flatnonzero(c>0)
  if not len(sel): continue
  ray=np.empty((len(sel),3),'f');ray[:]=d
  hit=scene.run(p[sel],ray,output=True)
  local=np.exp(-np.minimum(np.abs(hit['tfar']),500.)/21.)
  occ[sel]+=c[sel]*(hit['primID']>=0)*(.36+.64*local)
  exposure[sel]+=c[sel]
 return 1.-occ/np.maximum(exposure,1e-6)
def bake(samples=2048,workers=8):
 started=time.perf_counter()
 _,_,_,p,n,_,f=read(SOURCE)
 cache=HERE/('visibility_'+digest(SOURCE.read_bytes())[:12]+'_'+str(samples)+'.npy')
 if cache.exists():return np.load(cache)
 print('Shell',len(p),'vertices.',samples,'sphere directions,',workers,'workers',flush=True)
 ids=np.linspace(0,len(p),workers+1,dtype=int)
 with ProcessPoolExecutor(workers) as pool:
  runs=[pool.submit(block,str(SOURCE),int(a),int(b),samples) for a,b in zip(ids,ids[1:])]
  ao=np.concatenate([f.result() for f in runs])
 assert ao.shape==(len(p),) and np.isfinite(ao).all()
 np.save(cache,ao)
 print('elapsed s',round(time.perf_counter()-started,2),'range',ao.min(),ao.max(),flush=True)
 return ao
if __name__=='__main__':bake(int(sys.argv[1]) if len(sys.argv)>1 else 2048)
