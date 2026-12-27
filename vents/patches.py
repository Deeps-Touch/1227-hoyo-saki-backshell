"""Project a measured aperture table into additional calibrated rings and extract trusted patches."""
from mergeframes import *
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
base=json.loads((home/'A69_cad.json').read_text())
ids=np.array([r['id'] for r in base]);X=np.array([r['center'] for r in base]);N=np.array([r['n'] for r in base])
Bcache=home/'Bcache'
def associate(cam,obs):
 Z=cam.project(X)
 U=np.array([o['p'] for o in obs])
 if not len(U):return []
 D=cdist(Z,U)
 cos=np.sum(unit(cam.center-X)*N,axis=1)
 nearest=np.argmin(D,axis=1)
 result=[]
 for i,j in enumerate(nearest):
  if np.argmin(D[:,j])!=i:continue
  view_cos=cos[i]
  if (view_cos if cam.key[:3]>='221' else abs(view_cos))<.48:continue
  q=obs[j]['q']
  if q<.024 or D[i,j]>13:continue
  L=max(obs[j]['bbox'])
  dpx=cam.f*15/np.linalg.norm(cam.center-X[i])
  if not .65*dpx<L<1.35*dpx:continue
  result.append(dict(id=int(ids[i]),key=cam.key,uv=Z[i].tolist(),position=U[j].tolist(),cos=float(view_cos),err=float(D[i,j]),idx=int(j)))
 return result
def prepare_views(cams,group,patches=True):
 group=str(group)
 def one(key):
  obsfile=home/'obs'/(key+'.json')
  if not obsfile.exists():return []
  cam=Camera(key,cams[key]);records=associate(cam,json.loads(obsfile.read_text())['vents'])
  if not records or not patches:return records
  im=cv.imread(str(home.parent/'source'/(key+'.jpg')),cv.IMREAD_GRAYSCALE)
  for r in records:
   x,y=np.rint(r['uv']).astype(int)
   r['gray']=im[y-70:y+71,x-70:x+71].copy()
  return records
 keys=sorted(k for k in cams if k.startswith(group+'/'))
 result=defaultdict(list)
 with ThreadPoolExecutor(3) as pool:
  for records in pool.map(one,keys):
   for r in records:result[r['id']].append(r)
 if patches:
  dst=Bcache/group;dst.mkdir(exist_ok=True,parents=True)
  for i,rows in result.items():
   np.savez(dst/('%03d.npz'%i),keys=[r['key'] for r in rows],cos=[r['cos'] for r in rows],gray=[r.pop('gray') for r in rows])
 (home/('Bobs_'+group+'.json')).write_text(json.dumps(result))
 n=sum(len(rows) for rows in result.values())
 if n:
  d=[r['err'] for rows in result.values() for r in rows]
  print(group,'holes',len(result),'views',n,'median before',np.round(np.percentile(d,[10,50,90]),3),'central',[(i,len(result[i])) for i in range(64,72)],flush=True)
 return result
if __name__=='__main__':
 groups=sys.argv[1:]
 cams=get_calib(); cams.update(compose([g for g in groups if int(g)>=221]))
 for g in groups:prepare_views(cams,g)
