from atlas import *
def makechart(g,C,res=2,where='fine'):
 shape,mask,t,a=init(g,res)
 X=g.point(t,a);N=g.normal(t,a);P=X-N*4.3
 # Rotating view bank. Look up the best angle within the turntable sequence,
 # project and blend neighbouring views after rejecting opposite-rim occlusions.
 target=np.degrees(np.arctan2(-N[:,1],-N[:,0]))%360
 cams=[k for k in C if k[:3]=='214']
 tot=np.zeros((len(P),3));s=np.zeros(len(P))
 for k in cams:
  c=C[k];direction=az(c);d=(target-direction+180)%360-180
  ids=np.flatnonzero(abs(d)<23)
  if not len(ids):continue
  R=center(c);look=R-P[ids];look/=np.linalg.norm(look,axis=1)[:,None]
  # reject rays blocked by another side at the lip
  aa=np.radians(direction);facing=np.c_[np.cos(aa),np.sin(aa)][0]
  X1=P[ids];den=look[:,:2]@facing
  b=(125-(X1[:,:2]-O[:2])@facing)/den
  q=X1+look*b[:,None];sign=sph(q)[1]
  clip=g.point(g.rim(sign),sign)
  b=((clip[:,:2]-X1[:,:2])@facing)/den
  dz=(X1[:,2]+look[:,2]*b)-clip[:,2]
  w=np.cos(d[ids]/23.*np.pi/2)**2*np.clip((dz-1)/18,0,1)
  xy=project(X1,c).astype('f')
  img=cv.imread('source/'+k+'.jpg')
  col=np.vstack([cv.remap(img,v[:,None],None,cv.INTER_LINEAR)[:,0] for v in np.array_split(xy,len(xy)//28000+1)])
  tot[ids]+=col*w[:,None];s[ids]+=w
 pixels=tot/np.maximum(s[:,None],.001)
 im=np.zeros(shape+(3,),np.uint8);im[mask]=np.rint(pixels).clip(0,255)
 base=cv.imread(where+'/unroll0.jpg')
 w=np.zeros(shape);w[mask]=np.clip(s*2,0,1)
 im=(im*w[:,:,None]+base*(1-w[:,:,None])).astype(np.uint8)
 cv.imwrite(where+'/full_inside.png',im)
 v=cv.cvtColor(im,cv.COLOR_BGR2GRAY).astype('f');l=cv.GaussianBlur(v,(0,0),sigmaX=7)
 highpass=np.where(mask,155+3.4*(v-l),0).clip(0,255).astype('uint8')
 check=cv.cvtColor(highpass,cv.COLOR_GRAY2BGR)
 for i in range(-300,320,25):
  p=(320+i)*res
  cv.line(check,(p,0),(p,im.shape[0]),(100,106,105),1,cv.LINE_AA)
  cv.line(check,(0,p),(im.shape[0],p),(100,106,105),1,cv.LINE_AA)
  cv.putText(check,str(i),(p+1,50),0,.46,(250,250,250),1,cv.LINE_AA)
  cv.putText(check,str(i),(15,p-1),0,.46,(250,250,250),1,cv.LINE_AA)
 cv.imwrite(where+'/map.jpg',check)
if __name__=='__main__':makechart(Skin.load('fine/model.npz'),camdata())
