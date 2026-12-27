"""Fit evidence from the photographic edge in the same pinhole camera as the manufactured solid."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
from surface import *
sys.path.insert(0,str(Path('compare').resolve()))
import compare as cm
import csv
def gather(model,cameras,dest,select):
 P=Path(dest);P.mkdir(exist_ok=True,parents=True)
 C=camdata(cameras);info=json.load(open(cameras))
 shell=cm.Shell(Path(model));slots=cm.derive_slots(shell,json.load(open('detail/local/pose.json')),5.61)
 def frame(name):
  c=cm.Camera(info[name])
  r=cm.contour(shell,c,cm.image(Path('source'),name),slots,interval=6)
  ok=r['flag']=='keep';p=r['uv'][ok];n=r['normal'][ok];e=r['signed'][ok];s=r['scale'][ok]
  q=p-n*.17;z=shell.depth(c,q);x=c.C+c.rays(q)*z[:,None]
  j=np.stack([np.sum((c.project(x+d*.01)-c.project(x))*n,axis=1)*100 for d in np.eye(3)],1)
  return np.c_[x,j,e,s,np.full(len(p),int(name[-4:]))]
 for g in sorted(set(k[:3] for k in C)):
  if select and g not in select:continue
  if (P/(g+'.npy')).exists():continue
  keys=[k for k in C if k[:3]==g]
  with cf.ThreadPoolExecutor(4) as pool:rows=np.vstack(list(pool.map(frame,keys)))
  np.save(P/(g+'.npy'),rows)
  print(g,len(keys),len(rows),'abs mm',np.quantile(abs(rows[:,6]*rows[:,7]),[.5,.9,.95]).round(3),'signed',np.median(rows[:,6]*rows[:,7]).round(3),flush=True)
if __name__=='__main__':gather(sys.argv[1],sys.argv[2],sys.argv[3],sys.argv[4:])
