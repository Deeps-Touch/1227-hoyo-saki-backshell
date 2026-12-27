from surface import *
def crest(kc):
 k,c=kc;out=Path('crest',k+'.npy');out.parent.mkdir(parents=True,exist_ok=True)
 if out.exists():return np.load(out)
 x,y=project([[0,0,225]],c)[0].round().astype(int)
 im=cv.imread('source/'+k+'.jpg')[y-1150:y+170]
 B,G,R=cv.split(cv.GaussianBlur(im,(5,5),1.35))
 good=((cv.subtract(R,B)>12)&(cv.subtract(R,G)>7))|(R<78)
 m=cv.morphologyEx(good.astype(np.uint8),cv.MORPH_OPEN,cv.getStructuringElement(cv.MORPH_ELLIPSE,(5,5)))
 cutoff=m.argmax(0);j=np.arange(len(cutoff));kk=(cutoff[:,None]+np.arange(-6,7)).clip(0,len(im)-1)
 s=im[kk,j[:,None]].astype('f')
 row=(gaussian_filter1d(s,1.1,axis=1,order=1)**2).sum(2)
 row=gaussian_filter1d(row,.7,axis=0)*np.exp(-.5*(np.arange(-6,7)/3.8)**2)
 v=row.argmax(1).clip(1,11)
 a,b,d=row[j,v-1],row[j,v],row[j,v+1]
 q=np.clip((d-a)/np.maximum(2*(2*b-a-d),1),-.5,.5)
 h=cutoff+v+q-6+y-1150
 h[cutoff==0]=6000
 h=median_filter(h,3)
 np.save(out,h)
 return h
def interp(h,x):
 ix=np.floor(x).astype(int).clip(0,len(h)-2)
 return h[ix]+(h[ix+1]-h[ix])*(x-ix)
def estimate(g,C,where):
 # Only consider views into the cavity for which the opposite rim is silhouetted.
 sel=[(k,c) for k,c in C.items() if int(k[:3])<=218 and (center(c)[2]-204)/np.linalg.norm(center(c)-O)>.12]
 with cf.ThreadPoolExecutor(5) as pool:P=list(pool.map(crest,sel))
 a=np.arange(0,360,.20);t=g.rim(a)
 t0=median_filter(t,21,mode='wrap')
 for it in range(9):
  X=g.point(t,a);X1=g.point(t+.2,a)
  A=[];q=[];dc=[]
  for (k,c),h in zip(sel,P):
   near=-np.cos(np.radians(a-az(c)))
   u,v=project(X,c).T;u1,v1=project(X1,c).T
   d=v-interp(h,u)
   dd=(v1-v-interp(h,u1)+interp(h,u))/.2
   dt=-d/np.minimum(-2,dd)
   dt[(near<.42)|(dd>-2)|(abs(dt)>14)|(abs(dd)>28)]=np.nan
   q.append(dt)
  q=np.array(q)
  e=np.nanquantile(q,.35,axis=0)
  e=np.nan_to_num(e)
  if it in (0,8):print('step',it,np.quantile(e,[0,.05,.5,.95,1]).round(3),'support',np.sum(np.isfinite(q),0).min())
  t+=np.clip(e*.91,-3.2,3.2)
  t=gaussian_filter1d(median_filter(t,size=3,mode='wrap'),1.,mode='wrap')
  t=np.clip(t,t0-10,t0+12)
 g.edge=t
 X=g.point(t,a)
 loc=json.load(open('detail/local/pose.json'))
 for name,lock in loc.items():
  Y=(X-lock['origin'])@np.array(lock['xyz_columns']);p=Y[(abs(Y[:,0])<=25)&(abs(Y[:,2])<12)]
  print(name,'mm x,y,z local',p[::12].round(2))
 print('bounds',X.min(0).round(1),X.max(0).round(1))
 np.savetxt(where+'/rim.csv',np.c_[a,t0,t,X,np.nanmedian(abs(q),axis=0)],fmt='%.5f',delimiter=',')
 return g
if __name__=='__main__':
 where=sys.argv[1] if len(sys.argv)>1 else 'fine'
 C=camdata(os.environ.get('CAMS','pose/cameras.json'))
 g=Skin.load(where+'/skin.npz');g=estimate(g,C,where)
 g.save(where+'/model.npz');check(g,C,where)
