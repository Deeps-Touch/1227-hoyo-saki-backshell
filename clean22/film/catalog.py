"""Real-mesh studio grids, using the fitted dual-latch assembly."""
import sys,os
sys.path.insert(0,'studio')
from studio import *
base=ROOT/'v3rev';out=Path(__file__).resolve().parent/'plates';out.mkdir(exist_ok=True)
q=json.load(open(base/'datum.json'))
A=np.array(q['world_to_print_rotation_rows']);C=np.array(q['origin_mm'])
cam0=poses()
def special(eye,up=[0,-1,0],dist=1180,margin=.828):
 return camera(C+A.T@[0,0,-55],A.T@eye,A.T@up,dist=dist,margin=margin,ground=True)
def cameras():
 return {'front':cam0['cover_in'],'left':special([1,0,0]),'back':special([0,.01,-1]),'right':special([-1,0,0]),
  'three':cam0['cover_out'],'other':special([-1,-.16,.81]),'rearside':special([.88,-.22,-1]),
  'rearother':special([-.91,-.19,-1]),'upper':special([.10,-1,.36],[0,-.3,-1]),
  'lower':special([-.10,1,.46],[0,-.36,1]),'rearhigh':special([0,-.72,-1]),
  'badge':cam0['badge'],'lock':cam0['lock'],'tongue':cam0['tongue']}
def grid(stage,imgs,names,dim,side,stem):
 w=h=dim*side
 # A single continuous stage across all tiles, including the shadow penumbra.
 canvas=np.zeros((h,w,4),'uint8')
 shadow=np.zeros((h,w),dtype=F)
 for k,name in enumerate(names):
  y=(k//dim)*side;x=(k%dim)*side
  cam=views[name];frame=imgs[name];a=frame[:,:,3:]/255.
  canvas[y:y+side,x:x+side]=np.concatenate([np.rint(frame[:,:,:3]*a).astype('uint8'),frame[:,:,3:]],axis=2)
  s=stage.ground(cam,side,side,ns=54)
  t=np.minimum(np.arange(side),np.arange(side)[::-1]).astype(F)
  fade=clip(t/(side*.143));fade=fade*fade*(3-2*fade)
  shadow[y:y+side,x:x+side]=s*fade[None,:]*fade[:,None]
 # Row chunks avoid excessive memory allocations on the 5.8k board.
 bg=np.empty((h,w,3),'uint8')
 for i in range(0,h,192):
  yy,xx=np.ogrid[i:min(i+192,h),:w]; xx=xx.astype(F)/w;yy=yy.astype(F)/h
  b=clip(.943-.075*(xx-.25)**2-.08*(yy-.78)**2-.019*xx+.014*yy)
  area=canvas[i:i+192]
  bg[i:i+192]=np.rint(clip(area[:,:,:3].astype(F)/255+(1-area[:,:,3:4].astype(F)/255)*b[:,:,None]*np.array([.982,.994,1.],F)*(1.-shadow[i:i+192,:,None]))*255).astype('uint8')
 save(out/(stem+'.png'),bg)
 save(out/(stem+'.jpg'),cv.resize(bg,(1200,1200),interpolation=cv.INTER_AREA))
 print('saved',stem,w,h,flush=True)
