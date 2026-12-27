from sym import *
def normal(p,X=X):
 ref=T-.2*(T-np.array([0,0,100]))
 n=unit(p-ref)
 x=unit(np.cross(n,np.eye(3)[np.argmin(np.abs(n))]));y=np.cross(n,x)
 L=np.array([x,y,n]);w=np.exp(-np.linalg.norm(X-p,axis=1)**2/(2*48**2))
 for _ in range(3):
  q=(X-p)@L.T
  u,v,z=q.T
  M=np.stack([np.ones(len(q)),u,v,u**2,u*v,v**2],axis=1)
  weight=w/(1+np.abs(z/35)**3)
  c=np.linalg.lstsq(M*weight[:,None],z*weight,rcond=1e-5)[0]
  n=unit(np.array([-c[1],-c[2],1.])@L)
  x=unit(np.cross(L[1],n));y=np.cross(n,x)
  L=np.array([x,y,n])
 return L
def ray_intersection(cam,uv,p,L):
 ray=cam.rays(uv); n=L[2]
 h=((p-cam.center)@n)/(ray@n)
 Z=cam.center+ray*h[:,None]
 return (Z-p)@L[:2].T
def harmonic2d(P):
 th=np.arange(90)*2*np.pi/90
 support=(P@np.stack([np.cos(th),np.sin(th)])).max(axis=0)
 m=np.mean(support)
 harm=(2/len(th))*np.sum(support[:,None]*np.exp(1j*th[:,None]*np.arange(1,13)),axis=0)
 return m,harm
def fit(cams,usel):
 views={a.key:a for a in load_views(cams,['214','215','216','217'],'vents')}
 result=[]
 for i,p in zip(idx,X):
  L=normal(p);s=t['vents'][i]
  entries=[]
  for ob in s['obs']:
   cam=views[ob['key']]
   v=cam.obs[ob['index']]; k=v['q']
   if k<.022:continue
   ray=unit(cam.center-p)
   a=ray@L[2]
   if abs(a)<.34:continue
   plane=p+np.sign(a)*1.75*L[2]
   P=ray_intersection(cam,v['poly'],plane,L)
   m,h=harmonic2d(P)
   if m<3 or m>10:continue
   entries.append(dict(key=ob['key'],sq=k,theta=np.angle(h[2])/3,a=a,m=m,h=h,P=P,q=v,score=k*abs(a)**2))
  entries.sort(key=lambda e:-e['score'])
  if not len(entries):
   print('No entries',i);continue
  best=entries[0]
  ang=np.angle(sum(e['score']*np.exp(3j*e['theta']) for e in entries[:14]))/3
  U=np.array([np.cos(ang),np.sin(ang)])@L[:2]
  N=L[2];V=np.cross(N,U)
  Lnew=np.stack([U,V,N])
  result.append((i,p,Lnew,entries))
 return result
if __name__=='__main__':
 cams=json.loads((home.parent/'pose'/'cameras.json').read_text())
 r=fit(cams,None)
 for i,p,L0,e in r:
  b=e[0]
  print('%2d'%i,b['key'],round(b['a'],2),np.round((b['m'],*np.abs(b['h'][:3])),2),np.round(L0[2]@B.T,2),'median',round(np.median([f['m'] for f in e[:6]]),2))
