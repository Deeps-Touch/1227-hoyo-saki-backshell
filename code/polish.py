from hull import *
from scipy.ndimage import gaussian_filter1d,minimum_filter1d,maximum_filter1d
def trace(args):
 k,c=args
 out=Path('polish',k+'.npy')
 if out.exists() and os.environ.get('REDO')!='1':return
 out.parent.mkdir(parents=True,exist_ok=True)
 img=cv.imread('source/'+k+'.jpg')
 m,R,p=profile(args)
 # recover silhouette in pixel coordinates, searching across the extremal rays.
 K,d,R,t=c
 a=np.arange(len(p))*2*np.pi/len(p)
 V=np.c_[np.cos(a),np.sin(a)]
 n=V*p[:,None]+m[:2]/m[2]
 rr=(n*n).sum(1);xy=K[:2,2]+(1+rr*(d[0]+d[1]*rr))[:,None]*n*K[0,0]
 o=project([O],c)[0]
 D=np.linalg.norm(xy-o,axis=1);V=(xy-o)/D[:,None]
 med=maximum_filter1d(minimum_filter1d(D,95,mode='wrap'),95,mode='wrap')
 med=minimum_filter1d(maximum_filter1d(med,210,mode='wrap'),210,mode='wrap')
 # Search for dark tabs / lock edges on the grey backdrop
 delta=np.arange(-25.,236.,3.)
 probe=o+V[:,None,:]*(med[:,None]+delta)[...,None]
 cols=cv.remap(img,probe.astype(np.float32),None,cv.INTER_LINEAR).astype(np.float32)
 bright=cols.mean(2)
 hit=(bright<82)|(cols[:,:,2]-cols[:,:,0]>20)
 indx=len(delta)-1-np.argmax(hit[:,::-1],axis=1)
 gain=med+delta[indx]-D
 test=(V[:,1]<-.42)&(indx>0)&(indx<len(delta)-3)&(gain>2)&(bright[:,-3:].mean(1)>106)&(gain<212)
 gain=median_filter(np.where(test,gain,0),size=21,mode='wrap')
 Dnew=D+gain
 Dnew=median_filter(Dnew,size=9,mode='wrap')
 # refine at maximum BGR edge response
 probe=o+V[:,None,:]*(Dnew[:,None]+np.arange(-8.,9.))[...,None]
 cols=cv.remap(img,probe.astype(np.float32),None,cv.INTER_LINEAR).astype(np.float32)
 G=gaussian_filter1d(cols,1.2,axis=1,order=1)
 response=gaussian_filter1d((G*G).sum(2),1.6,axis=0,mode='wrap')
 response*=np.exp(-.5*((np.arange(17)-8)/4.5)**2)[None,:]
 ix=np.argmax(response,axis=1).clip(1,15)
 s=response[np.arange(len(p))[:,None],ix[:,None]+np.array([-1,0,1])]
 adj=np.clip(.5*(s[:,2]-s[:,0])/np.maximum(2*s[:,1]-s[:,0]-s[:,2],1),-.5,.5)
 df=gaussian_filter1d(np.where(s[:,1]>20,ix+adj-8,0),1.4,mode='wrap')
 poly=o+V*(Dnew+df)[:,None]
 np.save(out,poly)
 if int(k[-4:]) in [1,13,15,25,31,50]:
  v=img.copy()
  cv.polylines(v,[poly.round().astype(np.int32)],True,(20,220,50),2,cv.LINE_AA)
  l,t,w,h=cv.boundingRect(poly.astype(np.float32));q=v[t-38:t+h+38,l-38:l+w+38].copy()
  if q.size:cv.imwrite('qc/p_'+k.replace('/','_')+'.jpg',cv.resize(q,(530,int(q.shape[0]*530/q.shape[1]))))
if __name__=='__main__':
 C=camdata(os.environ.get('CAMS','pose/cameras.json'))
 with cf.ThreadPoolExecutor(4) as pool:list(pool.map(trace,C.items()))

