from geo import *
import concurrent.futures as cf
cv.setNumThreads(1)
def disk(n):return cv.getStructuringElement(cv.MORPH_ELLIPSE,(n,n))
def isolate(k,c):
 img=cv.imread('source/'+k+'.jpg')
 H,W=img.shape[:2]
 x0,y0=project([[0,0,192]],c)[0].round().astype(int)
 rad=int(184*c[0][0,0]/np.linalg.norm(center(c)-[0,0,192]))
 l,r=max(0,x0-rad),min(W,x0+rad)
 t,b=max(0,y0-rad),min(H,y0+rad)
 roi=img[t:b,l:r]
 B,G,R=cv.split(cv.GaussianBlur(roi,(7,7),1.75))
 red=cv.subtract(R,B)
 tone=cv.subtract(R,G)
 ok=(red>=16)&(tone>7)&(R>51)&(cv.subtract(G,B)>1)
 Y,X=np.ogrid[t:b,l:r]
 bottom=(Y>y0+.33*rad)&(abs(X-x0)<.42*rad)
 ok&=~bottom|((R>50)&(tone>8)&(red>18))
 D=255*ok.astype('uint8')
 D=cv.morphologyEx(D,cv.MORPH_OPEN,disk(7))
 D=cv.morphologyEx(D,cv.MORPH_CLOSE,disk(9))
 C,_=cv.findContours(D,cv.RETR_EXTERNAL,cv.CHAIN_APPROX_SIMPLE)
 A=np.zeros(D.shape,np.uint8);cv.drawContours(A,[max(C,key=cv.contourArea)],-1,255,-1)
 S=cv.resize(A,None,fx=.25,fy=.25,interpolation=cv.INTER_AREA)
 S=cv.morphologyEx(S,cv.MORPH_OPEN,disk(15))
 S=cv.morphologyEx(S,cv.MORPH_CLOSE,disk(33))
 T=cv.resize(S,(r-l,b-t))>127
 A[bottom&~T]=0
 A[(~bottom)&T&(R<110)]=255
 A=cv.morphologyEx(A,cv.MORPH_CLOSE,disk(13))
 # Project smooth lower contour across small islands of same-colour support material.
 v=np.arange(r-l);j=np.flatnonzero((abs(v+l-x0)<rad*.59))
 low=A.shape[0]-1-(A[::-1,j]>0).argmax(0)
 good=(abs(j+l-x0)>.30*rad)
 for tol in [45,25,14,9]:
  p=np.polyfit(j[good],low[good],4)
  val=np.polyval(p,j)
  good=np.abs(low-val)<tol
  if good.sum()<25:break
 mid=(abs(j+l-x0)<rad*.36)&(np.abs(low-val)>10)
 if mid.any() and good.sum()>25:
  js=j[mid]
  yy=np.arange(b-t)[:,None]
  A[:,js]=np.where(yy>val[mid],0,np.where(yy>val[mid]-32,255,A[:,js]))
 # Remove neutral areas visible through the holes, preserving screws, tape, and hardware.
 B0=A-D*(A>0)
 n,labels,stats,centroids=cv.connectedComponentsWithStats(B0)
 keep=(stats[:,4]>120)&(stats[:,4]<3600)&(np.maximum(stats[:,2],stats[:,3])<99)
 keep[centroids[:,1]<.59*rad]=False;keep[0]=False
 mask=A.copy();mask[keep[labels]]=0;mask=cv.morphologyEx(mask,cv.MORPH_CLOSE,disk(7))
 full=np.zeros((H,W),np.uint8);full[t:b,l:r]=mask
 return full,img,(l,t,r,b)
def do(k):
 out=Path('mask',k+'.png');out.parent.mkdir(parents=True,exist_ok=True)
 if out.exists() and not sample and os.environ.get('RERUN')!='1':return
 full,img,(l,t,r,b)=isolate(k,C[k])
 cv.imwrite(str(out.with_suffix('.tmp.png')),full,[cv.IMWRITE_PNG_COMPRESSION,2]);os.replace(out.with_suffix('.tmp.png'),out)
 if sample or int(k[-4:])%10==1:
  roi=img[t:b,l:r].copy();roi[full[t:b,l:r]==0]=[84,108,68]
  v=cv.resize(roi,(432,432),interpolation=cv.INTER_AREA)
  cv.putText(v,k,(6,20),0,.6,(255,255,255),1,cv.LINE_AA)
  cv.imwrite('qc/m_'+k.replace('/','_')+'.jpg',v)
  return v
if __name__=='__main__':
 C=camdata(os.environ.get('CAMS','pose/cameras.json'));sample=len(sys.argv)>1
 with cf.ThreadPoolExecutor(5) as p:
  res=list(p.map(do,sys.argv[1:] if sample else C.keys()))
 if sample:cv.imwrite('qc/m_check.jpg',np.vstack([np.hstack(res[i:i+3]) for i in range(0,len(res),3)]))




