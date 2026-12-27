from profiles import *
def template(r):
 # 2D shape via support function around the median Steiner point. Use near-normal, high-contrast contours.
 theta=np.arange(180)*np.pi/90
 D=np.stack([np.cos(theta),np.sin(theta)])
 sheets=[];details=[];mvar=[]
 for i,p,L,entries in r:
  q=[]
  for e in entries[:7]:
   h=e['h'];m=e['m'];a=e['a']
   if abs(a)<.88 or abs(h[1])>.42 or m<6.6 or m>8.1 or e['sq']<.055:continue
   x0=np.array([h[0].real,h[0].imag])
   angle=e['theta'];c=np.cos(angle);s=np.sin(angle)
   pts=(e['P']-x0)@np.array([[c,-s],[s,c]])
   R=(pts@D).max(axis=0)
   q.append(R)
   mvar.append((e['key'],i,m,a,*x0))
  if q:
   r0=np.median(q,axis=0)
   sheets.append(r0)
   details.append((i,len(q),r0.mean()))
 h=np.median(sheets,axis=0)
 h=np.median([np.roll(u,k) for u in (h,h[(-np.arange(len(h)))%len(h)]) for k in (0,60,-60)],axis=0)
 # Convert support lines to radial distance by intersection of half spaces
 dot=D.T@D
 rad=np.min(h[None,:]/np.clip(dot,.001,None),axis=1)
 rad=np.mean([np.roll(rad,i) for i in [-1,0,1]],axis=0)
 P=D.T*rad[:,None]
 print('samples',len(mvar),'holes',len(details),'r',np.round(np.percentile([w[2] for w in mvar],[5,25,50,75,95]),3))
 print('h',np.round(h[:31:3],3),'rad',np.round(rad[:31:3],3))
 print('width height area',np.round(np.ptp(P,axis=0),3),cv.contourArea(P.astype(np.float32)))
 np.savetxt(home/'template_mm.csv',P,delimiter=',',header='U_mm,V_mm',comments='',fmt='%.6f')
 return P
if __name__=='__main__':
 cams=json.loads((home.parent/'pose'/'cameras.json').read_text())
 r=fit(cams,None)
 template(r)
