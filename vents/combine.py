from detail import *
from profiles import normal,harmonic2d,ray_intersection
C43={14:(251,397),16:(336,364),20:(552,378),19:(633,417),36:(297,455),34:(584,468),51:(252,668),61:(522,683),59:(609,684),17:(133,783),41:(178,783),53:(244,839),63:(325,887),55:(598,857),45:(672,806),33:(713,813),37:(187,868),43:(649,887),48:(268,926),49:(567,937),54:(368,954),56:(461,963),31:(205,952),39:(627,970),44:(302,1000),38:(524,1010),46:(410,1022),29:(253,1027),28:(577,1040),32:(360,1058),40:(461,1066),24:(408,1111)}
C44={14:(222,255),16:(311,212),20:(559,209),19:(649,251),36:(269,298),34:(591,297),25:(139,433),42:(229,429),50:(316,425),58:(427,421),52:(540,424),47:(635,424),27:(736,421),17:(123,694),41:(165,675),53:(240,730),63:(330,767),55:(628,720),45:(708,665),33:(755,680),37:(183,773),43:(690,761),48:(279,822),49:(598,811),54:(385,845),56:(489,844),31:(217,864),39:(670,854),44:(321,906),38:(561,898),46:(440,919),29:(278,955),28:(619,942),32:(392,974),40:(498,972),24:(452,1037),21:(337,1028),26:(567,1018)}
details={37:C37,43:C43,44:C44}
additional={
 37:{64:(345,626),65:(450,635),66:(314,790),67:(405,812),68:(481,814),69:(573,799),70:(439,880),71:(543,869)},
 43:{64:(335,674),65:(429,682),66:(304,821),67:(385,842),68:(458,848),69:(540,834),70:(418,906),71:(512,891)},
 44:{66:(301,694),67:(393,709),68:(474,706),69:(565,690),70:(434,775),71:(538,760)}
}
def segment(im,p):
 # Detect saturated-peach to neutral/black transition for the visible central opening
 x,y=np.rint(p).astype(int);r=100;sub=im[y-r:y+r+1,x-r:x+r+1]
 if sub.shape[:2]!=(201,201):return
 g=cv.GaussianBlur(cv.cvtColor(sub,cv.COLOR_BGR2GRAY),(5,5),1.2)
 hsv=cv.cvtColor(cv.GaussianBlur(sub,(7,7),1.1),cv.COLOR_BGR2HSV)
 b,gg,rr=cv.split(cv.GaussianBlur(sub,(5,5),.96).astype(float))
 signal=np.clip((rr-b)*.6+rr*.18,0,255).astype(np.uint8)
 segs=[]
 for k,mask in enumerate([cv.threshold(signal,0,255,cv.THRESH_BINARY_INV+cv.THRESH_OTSU)[1],cv.threshold(g,0,255,cv.THRESH_BINARY_INV+cv.THRESH_OTSU)[1],cv.Canny(g,7,21),cv.Canny(signal,6,16)]):
  if k>=2:mask=cv.morphologyEx(mask,cv.MORPH_CLOSE,np.ones((3,3),np.uint8))
  for c in cv.findContours(mask,cv.RETR_LIST,cv.CHAIN_APPROX_SIMPLE)[0]:
   a=cv.contourArea(c)
   if not 2100<a<17500:continue
   z=cv.moments(c)
   off=np.array([z['m10'],z['m01']])/a-r
   if np.linalg.norm(off)>35:continue
   solid=a/cv.contourArea(cv.convexHull(c))
   if solid<.86:continue
   poly=c.reshape(-1,2)+[x-r,y-r]
   center=off+[x,y]
   m,h=harmonic2d(poly-center)
   q=solid*min(1.,abs(h[2])/m/.105)*(1.2 if k==0 else 1)*np.exp(-np.linalg.norm(off)/35)
   segs.append((q,center,poly))
 if not segs:return
 return max(segs,key=lambda z:z[0])[1:]
def calibrate(cad):
 result={}
 for i,marks in details.items():
  key='226/%04d'%i
  cam=estimate(key,marks,cad)
  im=cv.imread(str(home.parent/'source'/(key+'.jpg')))
  valid={}
  for j,r in cad.items():
   p=cam.project(r['center'])[0]
   sample=segment(im,p)
   if sample is not None and np.linalg.norm(sample[0]-p)<15:valid[j]=sample
  extra={}
  for j,pos in additional[i].items():
   sample=segment(im,np.array(pos)*2752/900.)
   if sample is None:print('missing',j)
   else:extra[j]=sample
  print(len(valid),len(extra))
  X=np.array([cad[j]['center'] for j in valid])
  uv=np.array([v[0] for v in valid.values()])
  K=cam.K.copy()
  def fun(y):
   K[0,0]=K[1,1]=y[6]
   proj=cv.projectPoints(X,y[:3],y[3:6],K,np.array([y[7],.023,0,0,0]))[0].reshape(-1,2)
   return np.r_[(proj-uv).ravel(),(y[6]-cam.K[0,0])/30,(y[7]+.032)/.02]
  x0=np.r_[cam.rot.ravel(),cam.t,cam.f,-.032]
  sol=least_squares(fun,x0,loss='soft_l1',f_scale=3.)
  y=sol.x
  print('refine',np.round(y[6:],4),'px',np.round(np.percentile(abs(sol.fun),[25,50,75,90]),2))
  cam=Camera(key,dict(K=K,R=cv.Rodrigues(y[:3])[0],t=y[3:6],dist=[y[7],.023,0,0,0]))
  result[i]=(cam,extra,valid)
 return result
def multi_solve(data,cad):
 out={}
 for j in additional[37]:
  obs=[(cam,v[j]) for cam,v,_ in data.values() if j in v]
  centers=np.array([c.center for c,_ in obs]);rays=np.array([c.rays(s[0])[0] for c,s in obs])
  A=np.eye(3)-rays[:,:,None]*rays[:,None,:]
  p=np.linalg.solve(A.sum(0),np.einsum('ijk,ik->j',A,centers))
  err=[np.linalg.norm(c.project(p)[0]-s[0]) for c,s in obs]
  span=np.max(angle(rays[0],rays[1:]))
  q=(p-T)@B.T
  print(j,'est pos',np.round(q,2),'span',round(float(span),1),'med',round(np.median(err),1))
  out[j]=dict(center=p)
 return out
if __name__=='__main__':
 cad={r['id']:r for r in json.load(open(home/'A_cad.json'))}
 data=calibrate(cad)
 add=multi_solve(data,cad)
 for cam,_,_ in data.values():visualize(cam,cad|add,name='estimated')
