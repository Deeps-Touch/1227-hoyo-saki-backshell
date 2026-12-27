"""Batch observations on EXIF-corrected images. Rerun when further images finish ingesting."""
from observe import *
import time,traceback
def one(path):
 group=path.parent.name
 serial=path.stem
 d=home/'obs'/group
 d.mkdir(parents=True,exist_ok=True)
 out=d/(serial+'.json')
 if out.exists() and out.stat().st_mtime>max(path.stat().st_mtime,(home/'observe.py').stat().st_mtime):return
 try:
  img=cv.imread(str(path))
  vis=home/'qa'/(group+'_'+serial+'.jpg') if int(serial)%12==1 else None
  ob=detect(img,vis)
  ob.update(group=group,frame=serial,dimension=[img.shape[1],img.shape[0]])
  tmp=out.with_suffix('.tmp')
  tmp.write_text(json.dumps(ob))
  os.replace(tmp,out)
  return(len(ob['rings']),len(ob['vents']))
 except Exception:
  print(path,traceback.format_exc(),flush=True)
def process():
 paths=sorted(p for p in (home.parent/'source').glob('2??/????.jpg') if 214<=int(p.parent.name)<=225 and p.with_suffix('.json').exists())
 (home/'qa').mkdir(exist_ok=True)
 print('Inspecting',len(paths),flush=True)
 start=time.time()
 with ThreadPoolExecutor(3) as pool:
  results=[]
  for r in pool.map(one,paths):
   if r is not None:
    results.append(r)
    if len(results)%25==0:
     print('New',len(results),'sec',round(time.time()-start,1),'avg R/V',np.mean(results,axis=0),flush=True)
 print('Processed',len(results),'sec',round(time.time()-start,1),flush=True)
 with open(home/'all.csv','w',newline='') as f:
  w=csv.writer(f);w.writerow(['group','frame','type','x_px','y_px','q','width','height'])
  for p in sorted((home/'obs').glob('*/*.json')):
   d=json.loads(p.read_text())
   for kind in ['rings','vents']:
    for v in d[kind]:w.writerow([d['group'],d['frame'],kind,*np.round(v['p'],3),v['q'],*v['bbox']])
if __name__=='__main__':process()
