"""Find an unobstructed view of each extremum in the original indexed mesh."""
import json, gzip, numpy as np
from pathlib import Path
from embreex.rtcore_scene import EmbreeScene
from embreex.mesh_construction import TriangleMesh
D=Path(__file__).resolve().parent
site=D.parent/'atlas/site'
summary=json.loads((D/'maps/summary.json').read_bytes())
for ver,name in {'v12':'v1-back','v14':'v1-light','v16':'v2-back','v17':'v2-light','v18':'v2-balance','v20':'v3-back','v21':'v4-back','v22':'v5-back'}.items():
 raw=gzip.decompress((site/'print/models'/(name+'.bin')).read_bytes())
 _,nv,nf,_=np.frombuffer(raw,dtype='<u4',count=4)
 p=np.frombuffer(raw,dtype='<f4',offset=16,count=nv*3).reshape(-1,3).copy()
 f=np.frombuffer(raw,dtype='<i4',offset=16+12*nv).reshape(-1,3).copy()
 scene=EmbreeScene();mesh=TriangleMesh(scene,p,f)
 for k,r in summary.items():
  if not k.endswith(ver) or 'peakEye' in r:continue
  i=r['peakVertex'];pt=p[i];tri=p[f[np.any(f==i,axis=1)]]
  ns=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0]);ns/=np.linalg.norm(ns,axis=1)[:,None]
  n=ns.mean(0);n/=np.linalg.norm(n)
  t=np.arange(8000);z=(t+.5)/len(t)*2-1;u=np.sqrt(1-z*z);d=np.ascontiguousarray(np.stack((u*np.cos(2.39996323*t),u*np.sin(2.39996323*t),z),axis=-1),dtype='f4')
  free=scene.run(pt+d*.01,d,output=True)['tfar']
  depth=np.minimum(165,free*.7)
  score=(d@n)+.5*np.min(d@ns.T,axis=1)+np.minimum(depth/130,1)*.6
  score[(depth<22)|(np.min(d@ns.T,axis=1)<.15)]=-10
  j=np.argmax(score);assert score[j]>0,k
  pos=pt+d[j]*depth[j];hit=scene.run(pos[None,:].copy(),-d[None,j].copy(),output=True)['tfar'][0]
  assert abs(hit-depth[j])<.01,(k,hit,depth[j])
  print(k,np.round(pt,1),np.round(d[j],2),round(float(depth[j])))
  r['peakEye']=np.round((pos*[-1,-1,1]+[0,0,48])*.001,9).tolist()
(D/'maps/summary.json').write_text(json.dumps(summary,indent=1)+'\n',encoding='utf8')
