from surface import *
from scipy.spatial.transform import Rotation as Rot
def frame():
 l=json.load(open('detail/local/pose.json'));a,b=[np.array(l[k]['origin']) for k in 'AB'];u=(a-b)/np.linalg.norm(a-b)
 v=np.cross([0,0,1],u);v=v/np.linalg.norm(v);w=np.cross(u,v)
 return np.array([u,v,w]),(a+b)/2
M,ctr=frame()
def chart(X):
 x,y,z=((X-O)@M.T).T
 t=np.arctan2(np.hypot(x,y),-z);a=np.arctan2(y,x)
 return np.c_[-t*np.cos(a),t*np.sin(a)]*128
def back(uv):
 x,y=uv.T;r=np.hypot(x,y);t=r/128
 d=np.c_[-x*np.sinc(t/np.pi)/128,y*np.sinc(t/np.pi)/128,-np.cos(t)]
 return sph(O+d@M)[:2]
def detail37():
 sys.path.insert(0,str(Path('vents').resolve()))
 os.chdir('vents')
 from detail import C37,estimate
 os.chdir('..')
 cad={r['id']:r for r in json.load(open('vents/A_cad.json'))}
 c=estimate('226/0037',C37,cad)
 return c.K,c.dist,c.R,c.t
def init(g,res=2):
 x=np.arange(-320*res,320*res+1)/res
 y,x=np.meshgrid(x,x,indexing='ij')
 t,a=back(np.c_[x.ravel(),y.ravel()])
 keep=(t<=g.rim(a))&(np.hypot(x,y).ravel()<310)
 t=t[keep];a=a[keep]
 return x.shape,keep.reshape(x.shape),t,a
def make(g,where,res=2):
 shape,mask,t,a=init(g,res)
 X=g.point(t,a)
 N=g.normal(t,a)
 P=X-N*4.
 c=detail37()
 def warp(k,c):
  im=cv.imread('source/'+k+'.jpg')
  uv=project(P,c).astype('f')
  uv0=np.full(shape+(2,),-2,dtype='f');uv0[mask]=uv
  return cv.remap(im,uv0,None,cv.INTER_LINEAR)
 im=warp('226/0037',c);cv.imwrite(where+'/unroll0.jpg',im)
 m=read_csv('vents/A_validated_rings.csv')
 pts=xyz(m[m['side']=='inside'])
 h=chart(pts)
 for p in h:
  x,y=np.rint((320+p)*res).astype(int);cv.circle(im,(x,y),7,(70,255,70),1)
 for j,v in enumerate(json.load(open('vents/A69_cad.json'))):
  x,y=np.rint((320+chart(np.array(v['center'])[None])[0])*res).astype(int)
  cv.circle(im,(x,y),11,(60,160,255),1)
 for i in range(-300,320,25):
  p=(320+i)*res
  cv.line(im,(p,0),(p,im.shape[0]),(100,100,100),1,cv.LINE_AA)
  cv.line(im,(0,p),(im.shape[0],p),(100,100,100),1,cv.LINE_AA)
  cv.putText(im,str(i),(p+1,50),0,.46,(250,250,250),1,cv.LINE_AA)
  cv.putText(im,str(i),(15,p-1),0,.46,(250,250,250),1,cv.LINE_AA)
 cv.imwrite(where+'/unroll.jpg',im)
if __name__=='__main__':
 where=sys.argv[1] if len(sys.argv)>1 else 'fine'
 make(Skin.load(where+'/model.npz'),where)


