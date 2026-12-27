from patches import *
def check(tfile,raw,group):
 T=json.load(open(home/tfile))
 cals=align_cameras({k:v for k,v in raw.items() if k[:3]==str(group)},T['R'],T['t'])
 records=[r for r in json.load(open(home/'A_validated.json'))['rings'] if r['side']=='outside' and r['high']>=5]
 M=np.array([r['center'] for r in records])
 mr=[]; vr=[]; central=[];frontal=[];per={}
 for k,v in cals.items():
  cam=Camera(k,v)
  obs=json.load(open(home/'obs'/(k+'.json')))
  if len(obs['rings']):
   D=cdist(cam.project(M),np.array([o['p'] for o in obs['rings']]))
   d=np.min(D,axis=1);mr.extend(d[d<10])
  U=np.array([o['p'] for o in obs['vents']])
  co=np.sum(unit(cam.center-X)*N,axis=1)
  D=cdist(cam.project(X),U)
  d=np.min(D,axis=1);valid=(d<20)&(co>.4)
  vr.extend(d[valid]);central.extend(d[valid&(ids>=64)])
  frontal.extend(d[valid&(co>.88)])
  per[k]=float(np.median(d[valid]))
 print(tfile,'n,med,p90',[[len(z),*np.round(np.percentile(z,[50,90]),2).tolist()] for z in [mr,vr,central,frontal] if len(z)],flush=True)
if __name__=='__main__':
 fixed=json.load(open('../turnB/cameras.json'))
 for f in ['B221_to_A.json','Bfixed221_to_A.json','Bfixed221_direct.json']:check(f,fixed,221)
