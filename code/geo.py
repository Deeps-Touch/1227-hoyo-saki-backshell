from pathlib import Path
import cv2 as cv,numpy as np,json,sys,os
def camdata(p='pose/cameras.json'):
 return {k:tuple(np.array(v[x]) for x in ['K','dist','R','t']) for k,v in json.load(open(p)).items()}
def project(X,camera):
 K,d,R,t=camera
 return cv.projectPoints(np.ascontiguousarray(X,dtype=float).reshape(-1,3),R,t,K,d)[0].reshape(-1,2)
def center(camera):return -camera[2].T@camera[3]
def rays(uv,camera):
 K,d,R,t=camera
 u=cv.undistortPoints(np.array(uv,float).reshape(-1,1,2),K,d).reshape(-1,2)
 v=np.c_[u,np.ones(len(u))]@R
 return v/np.linalg.norm(v,axis=1)[:,None]
def az(c):
 o=center(c)
 return np.mod(np.degrees(np.arctan2(o[1],o[0])),360)
def closest(C,g,target):
 names=[n for n in C if n.startswith(g+'/')]
 return min(names,key=lambda n:abs((az(C[n])-target+180)%360-180))
def contact():
 C=camdata()
 rows=[]
 for g in ['214','215','216','217','218','219','220','221','222','223','224','225']:
  if not any(n.startswith(g+'/') for n in C):continue
  imgs=[]
  for a in [80,170,260,350]:
   n=closest(C,g,a)
   x=cv.imread('source/'+n+'.jpg',cv.IMREAD_REDUCED_COLOR_4)
   p=project([[0,0,195]],C[n])[0]/4;radius=150*C[n][0][0,0]/np.linalg.norm(center(C[n])-[0,0,195])/4
   M=np.array([[145/radius,0,145-145*p[0]/radius],[0,145/radius,145-145*p[1]/radius]])
   q=cv.warpAffine(x,M,(290,290))
   cv.putText(q,n+' %d'%az(C[n]),(5,19),0,.47,(100,255,255),1,cv.LINE_AA)
   imgs.append(q)
  rows.append(np.hstack(imgs))
 cv.imwrite('qc/rings.jpg',np.vstack(rows))
if __name__=='__main__':contact()
