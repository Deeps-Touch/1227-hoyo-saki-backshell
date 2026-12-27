"""Real-mesh studio grids, using the fitted dual-latch assembly."""
import sys,os
sys.path.insert(0,'studio')
from studio import *
base=ROOT/'v23';out=base/'plates';out.mkdir(exist_ok=True)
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
if __name__=='__main__':
 final='--full' in sys.argv
 side=1920 if final else 600
 aa=2 if final else 1
 if not final:out=base/'proof';out.mkdir(exist_ok=True)
 views=cameras()
 for name in ('front','three'):views[name]['margin']=.828
 stage=Studio(base/'photo_frame/back.stl',False,1024 if final else 64,cache=Path('micro/film23/cache'))
 for name in ('badge','lock','tongue'):
  width=2560 if final else 1056
  cam=views[name]
  if name=='badge':
   cam['dist']=133;cam['wide']=96.
  if name=='lock':cam['dist']=109;cam['wide']=59.
  if name=='tongue':cam['dist']=120;cam['wide']=84.
  v=stage.frame(cam,width,round(width*.5625),name,aa,True,False,56 if final else 0,1140)
  save(out/(name+'.png'),v)
  print('saved',name,flush=True)
 if "--details" in sys.argv:sys.exit(0)
 cells={}
 four=['front','left','right','back']
 nine=['three','upper','other','left','front','right','rearside','back','rearother']
 for name in dict.fromkeys(four+nine+['lower','rearhigh']):
  cam=views[name]
  cells[name]=stage.frame(cam,side,side,name,aa,False,False,32 if final else 0,810)
  lay=cells[name].copy()
  lay[:,:,:3]=np.rint(lay[:,:,:3]*(lay[:,:,3:4]/255)).astype('uint8')
  save(out/'views'/(name+'.png'),composite(lay,stage.ground(cam,side,side,ns=42)))
  print('saved',name,time.strftime('%H:%M:%S'),flush=True)
  if name=='back':grid(stage,cells,four,2,side,'four')
 grid(stage,cells,nine,3,side,'nine')
 save(out/'pair.png',pair(stage,3840 if final else 1280,aa,24 if final else 0,910))
 print('done',flush=True)
