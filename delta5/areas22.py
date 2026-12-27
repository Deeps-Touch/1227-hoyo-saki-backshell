"""Classify nonzero samples using separated print-coordinate windows."""
import numpy as np, gzip, json
from pathlib import Path
D=Path(__file__).resolve().parent
out={}
for name,src in [('v21-v22','v5-back'),('v22-v21','v4-back')]:
 d=np.frombuffer(gzip.decompress((D/'maps'/(name+'.bin')).read_bytes()),dtype='<u2')
 p=np.frombuffer(gzip.decompress((D.parent/'atlas/site/print/models'/(src+'.bin')).read_bytes()),dtype='<f4',offset=16,count=3*len(d)).reshape(-1,3)
 rec=out[name]=dict(n=len(d),nonzero=int((d>0).sum()))
 for part,mask in [('badge',p[:,1]>100),('crown',(p[:,1]<-100)&(p[:,2]<-20)),('root',(p[:,1]<-100)&(p[:,2]>=-20)),('other',abs(p[:,1])<=100)]:
  t=mask & (d>0)
  if t.any(): rec[part]=dict(n=int(t.sum()),lower=p[t].min(0).tolist(),upper=p[t].max(0).tolist(),max_mm=int(d[t].max())/1000)
  else: rec[part]=dict(n=0)
 print(name,'nonzero',rec['nonzero'],'in badge-side window',rec['badge']['n'],flush=True)
(D/'areas22.json').write_text(json.dumps(out,indent=2),encoding='utf8')
