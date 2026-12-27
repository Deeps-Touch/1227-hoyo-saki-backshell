"""Parallelized deterministic visibility preparation. Same Studio rays and material occlusion."""
import sys,os,time
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
from types import SimpleNamespace
import numpy as np
from embreex.rtcore_scene import EmbreeScene
from embreex.mesh_construction import TriangleMesh
from prep import Studio,load,D
def block(v,f,p,n,directions,folder,j):
    scene=EmbreeScene()
    tri=TriangleMesh(scene,v,f)
    alpha,t=Studio.prepare(SimpleNamespace(scene=scene,dirs=directions),p,n)
    np.savez(folder/(str(j)+'.npz'),ambient=alpha,field=t)
def concurrent(self,p,n):
    start=time.perf_counter()
    workers=7
    folder=D/'tempblocks'
    folder.mkdir(exist_ok=True)
    with ProcessPoolExecutor(workers) as x:
        ids=np.linspace(0,len(p),workers+1,dtype=int)
        tasks=[x.submit(block,self.v,self.f,p[a:b],n[a:b],self.dirs,folder,i) for i,(a,b) in enumerate(zip(ids,ids[1:]))]
        for t in tasks:t.result()
    ambient=np.empty(len(p),dtype='f')
    vis=np.empty((len(p),len(self.dirs)),dtype='u1')
    for i,(a,b) in enumerate(zip(ids,ids[1:])):
        with np.load(folder/(str(i)+'.npz')) as chunk:
            ambient[a:b]=chunk['ambient']
            vis[a:b]=chunk['field']
    print('total parallel preparation',round(time.perf_counter()-start,2),flush=True)
    return ambient,vis
if __name__=='__main__':
    version=sys.argv[1] if len(sys.argv)>1 else 'v23'
    samples=int(sys.argv[2]) if len(sys.argv)>2 else 1024
    Studio.prepare=concurrent
    s=load(version,samples)
    if version=='v3final':
        ref=next((D/'ref/film/cache').glob('*_1024_v4.npz'))
        old=np.load(ref)
        print('worst occlusion',abs(old['ambient']-s.ambient).max(),'field agreement',np.mean(old['vfield']==s.vfield))
