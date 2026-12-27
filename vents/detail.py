from sym import *
from scipy.optimize import least_squares
C37={14:(242,344),16:(336,307),20:(580,314),19:(671,354),36:(294,398),34:(615,411),4:(111,491),25:(157,518),42:(258,526),50:(345,530),58:(453,532),52:(564,539),47:(647,540),27:(747,537),7:(788,514),10:(115,586),35:(170,596),51:(257,627),59:(644,639),30:(728,615),15:(780,608),32:(375,1074),40:(484,1078),46:(433,1020),54:(388,945),56:(485,950),24:(424,1145)}
def estimate(key,marks,cad):
 data=json.loads((home.parent/'source'/(key+'.json')).read_text()); f=data['lens']*1350/35.9
 K=np.array([[f,0,450],[0,f,675],[0,0,1.0]])
 pts=np.array([cad[j]['center'] for j in marks])
 obs=np.array(list(marks.values()),float)
 ok,w,t,inlier=cv.solvePnPRansac(pts,obs,K,None,flags=cv.SOLVEPNP_EPNP,reprojectionError=13,iterationsCount=500)
 if not ok:raise ValueError('PnP')
 def fun(x):
  K[0,0]=K[1,1]=x[6]
  projected=cv.projectPoints(pts,x[:3],x[3:6],K,np.array([x[7],0,0,0,0]))[0].reshape(-1,2)
  return np.r_[(projected-obs).ravel(),(x[6]-f)/150,x[7]/.15]
 sol=least_squares(fun,np.r_[w.ravel(),t.ravel(),f,0],loss='soft_l1',f_scale=4.)
 x=sol.x
 print(key,'rmse',np.std(sol.fun),'med',np.median(np.abs(sol.fun)),'intrinsic',x[6:])
 K[:2]*=2752/900.
 return Camera(key,dict(K=K,R=cv.Rodrigues(x[:3])[0],t=x[3:6],dist=[x[7],0,0,0,0]))
def visualize(cam,cad,name='detail_tags'):
 im=cv.imread(str(home.parent/'source'/(cam.key+'.jpg')))
 for j,rec in cad.items():
  p=np.array(rec['center'])
  q=cam.project(p)[0]
  if not 0<q[0]<im.shape[1] or not 0<q[1]<im.shape[0]:continue
  cv.drawMarker(im,tuple(np.rint(q).astype(int)),(50,255,80),cv.MARKER_CROSS,20,4)
  cv.putText(im,str(j),tuple(np.rint(q+[12,-5]).astype(int)),0,1.4,(255,215,0),3,cv.LINE_AA)
 cv.imwrite(str(home/(name+'_'+cam.key[-4:]+'.jpg')),cv.resize(im,(900,1350),interpolation=cv.INTER_AREA))
if __name__=='__main__':
 cad={r['id']:r for r in json.load(open(home/'A_cad.json'))}
 cam=estimate('226/0037',C37,cad);visualize(cam,cad)
