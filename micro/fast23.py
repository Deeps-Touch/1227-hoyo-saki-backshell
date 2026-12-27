from catalogue23 import *
import catalogue23 as cg
import os,sys,subprocess
from concurrent.futures import ThreadPoolExecutor
os.environ.update(OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1')
cv.setNumThreads(1)
temp=base/'parallel';temp.mkdir(exist_ok=True);cg.out=temp
four=['front','left','right','back'];nine=['three','upper','other','left','front','right','rearside','back','rearother']
allnames=list(dict.fromkeys(four+nine+['lower','rearhigh']))
side=1920;views=cameras();cg.views=views
for n in ['front','three']:views[n]['margin']=.828
def init():return Studio(base/'photo_frame/back.stl',False,1024 if True else 64,cache=Path('micro/film23/cache'))
if len(sys.argv)>1:
 stage=init()
 for name in sys.argv[1:]:
  if name=='pair':
   save(temp/'pair.png',pair(stage,3840,2,24,910));continue
  f=views[name];cam=stage.frame(f,side,side,name,2,False,False,32,810)
  np.save(temp/(name+'.npy'),cam)
  lay=cam.copy();lay[:,:,:3]=np.rint(lay[:,:,:3]*(lay[:,:,3:4]/255)).astype('uint8')
  save(temp/'views'/(name+'.png'),composite(lay,stage.ground(f,side,side,ns=42)))
  print('ready',name,time.strftime('%H:%M:%S'),flush=True)
else:
 def worker(names):
  subprocess.run([sys.executable,'-B','micro/fast23.py',*names],check=True)
 with ThreadPoolExecutor(7) as pool:list(pool.map(worker,[['pair']]+[allnames[i::6] for i in range(6)]))
 cells={n:np.load(temp/(n+'.npy')) for n in allnames}
 stage=init()
 with ThreadPoolExecutor(2) as pool:
  b=pool.submit(cg.grid,stage,cells,four,2,side,'four')
  cg.grid(stage,cells,nine,3,side,'nine')
  b.result()
 print('all grids ready')
