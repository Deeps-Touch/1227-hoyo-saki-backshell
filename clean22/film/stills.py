from catalog import *
import catalog as cg
import subprocess,concurrent.futures as cf
from prep import load,D
from relight import replace_shell
cv.setNumThreads(1)
four=['front','left','right','back'];nine=['three','upper','other','left','front','right','rearside','back','rearother']
allnames=list(dict.fromkeys(four+nine+['lower','rearhigh']));side=1920;views=cameras();cg.views=views
for n in ['front','three']:views[n]['margin']=.828
def init():
 st=load('v3rev',1024)
 db=np.load(D/'transport.npz')
 ns=len(db['ambient']);co=db['directions']
 original=st.light
 def light(H,name):
  out,key,fill,rim=original(H,name)
  y=st.dirs.astype('d');x2,y2,z=y.T
  harmonics=np.column_stack((np.ones(len(y)),x2,y2,z,x2*y2,x2*z,y2*z,x2*x2-y2*y2,3*z*z-1,x2*(x2*x2-3*y2*y2),y2*(3*x2*x2-y2*y2),x2*y2*z,(x2*x2-y2*y2)*z,x2*(5*z*z-1),y2*(5*z*z-1),z*(5*z*z-3)))
  a=y@H
  def lob(v,k):
   q=np.exp(k*((a@v)-1.))
   return q/max(.0001,q@np.maximum(a@v,0.))
  weights=(np.array([lob(key,15 if name=='badge' else 7.8),lob(fill,4.),lob(rim,8.)])@harmonics)
  out[:ns,3]=db['ambient']
  out[:ns,4:]=np.clip(co@weights.T,0,1)
  return out,key,fill,rim
 st.light=light
 return st
if sys.argv[1:]:
 s=init()
 for name in sys.argv[1:]:
  if name=='pair':save(out/'pair.png',pair(s,3840,2,0,910));continue
  cam=views[name]
  dims={'badge':(133,96.),'lock':(109,59.),'tongue':(120,84.)}
  if name in dims:
   cam['dist'],cam['wide']=dims[name]
   save(out/(name+'.png'),s.frame(cam,2560,1440,name,2,True,False,0,1140))
  else:
   buf=s.frame(cam,side,side,name,2,False,False,0,810)
   np.save(D/(name+'.npy'),buf)
   buf[:,:,:3]=np.rint(buf[:,:,:3]*(buf[:,:,3:4]/255)).astype('uint8')
   save(out/'views'/(name+'.png'),composite(buf,s.ground(cam,side,side,ns=42)))
  print('ready',name,time.strftime('%H:%M:%S'),flush=True)
else:
 start=time.time()
 def worker(names):
  subprocess.run([sys.executable,'-B',__file__,*names],check=True)
 with cf.ThreadPoolExecutor(7) as pool:
  list(pool.map(worker,[['front','back'],['pair'],['three','other'],['left','right','rearhigh'],['lock','tongue'],['badge','upper'],['lower','rearother','rearside']]))
 cells={n:np.load(D/(n+'.npy')) for n in allnames}
 s=init()
 with cf.ThreadPoolExecutor(2) as pool:
  b=pool.submit(cg.grid,s,cells,four,2,side,'four')
  cg.grid(s,cells,nine,3,side,'nine')
  b.result()
 print('total',time.time()-start,flush=True)
