"""Image-only ring and rounded triangular vent observations. Coordinates normalized to EXIF-upright 2752 x 4128 JPEGs."""
from pathlib import Path
import json,csv,os,sys,numpy as np,cv2 as cv
from concurrent.futures import ThreadPoolExecutor
cv.setNumThreads(1)
home=Path(__file__).resolve().parent
def ellipse(r):
 return cv.getStructuringElement(cv.MORPH_ELLIPSE,(2*r+1,2*r+1))
def mask_frame(im):
 h,w=im.shape[:2]; sm=cv.resize(im,(w//4,h//4),interpolation=cv.INTER_AREA);HSV=cv.cvtColor(sm,cv.COLOR_BGR2HSV)
 base=cv.inRange(HSV,(2,32,76),(15,145,255));base[int(len(base)*.75):]=0
 coarse=cv.morphologyEx(base,cv.MORPH_OPEN,ellipse(2))
 coarse=cv.morphologyEx(coarse,cv.MORPH_CLOSE,ellipse(4))
 cnt=max(cv.findContours(coarse,cv.RETR_EXTERNAL,cv.CHAIN_APPROX_SIMPLE)[0],key=lambda c:cv.contourArea(c)/(1+(.004*cv.pointPolygonTest(c,(im.shape[1]/8.,im.shape[0]/8.),True))**2*(cv.pointPolygonTest(c,(im.shape[1]/8.,im.shape[0]/8.),False)<0)))
 region=cv.drawContours(np.zeros_like(base),[cnt],0,255,-1)
 solid=cv.erode(region,ellipse(4));rx,ry,rw,rh=cv.boundingRect(cnt)
 solid[:ry+2,:]=0
 return solid,region,(rx*4,ry*4,rw*4,rh*4)
def params(c):
 area=abs(cv.contourArea(c))
 if area<=1:return
 bbox=cv.boundingRect(c)
 hull=cv.convexHull(c); ha=cv.contourArea(hull)
 xx=cv.moments(c)
 x=xx['m10']/area;y=xx['m01']/area
 return x,y,area,hull,ha,bbox
def angles_angle(c):
 T=c.reshape(-1,2); hull=cv.convexHull(c)
 m=cv.moments(hull)
 p=np.array([m['m10'],m['m01']])/m['m00']
 # Affine whitening using area moments, then fit periodic third harmonic
 C=np.array([[m['mu20'],m['mu11']],[m['mu11'],m['mu02']]])/m['m00']
 vals,V=np.linalg.eigh(C)
 if vals[0]<1e-3:return
 W=(V/np.sqrt(vals))@V.T
 transformed=(hull.reshape(-1,2)-p)@W
 th=np.linspace(0,2*np.pi,54,endpoint=False)
 rad=np.max(transformed@np.array([np.cos(th),np.sin(th)]),axis=0)
 harmonic=2*np.mean(rad[:,None]*np.exp(1j*th[:,None]*np.arange(1,6)),axis=0)/np.mean(rad)
 direction=np.angle(harmonic[2])/3
 basis=np.arange(3)*2*np.pi/3+direction
 corner=np.column_stack([np.cos(basis),np.sin(basis)])*np.max(rad)@np.linalg.inv(W)+p
 return np.sqrt(vals),np.abs(harmonic),corner
def unique(candidates,k):
 selected=[]
 for q in sorted(candidates,key=lambda s:-s['q']):
  if all((q['p'][0]-z['p'][0])**2+(q['p'][1]-z['p'][1])**2>k*k for z in selected):
   selected.append(q)
 return selected
def detect(im,verbose=False):
 H,W=im.shape[:2]
 assert W==2752 and H==4128
 body,mask,(x0,y0,w,h)=mask_frame(im)
 x1=min(x0+w+4,W);y1=min(y0+h+4,H);x0=max(0,x0-4);y0=max(0,y0-4)
 crop=im[y0:y1,x0:x1]
 g=cv.cvtColor(crop,cv.COLOR_BGR2GRAY)
 g=cv.GaussianBlur(g,(5,5),.92)
 HSV=cv.cvtColor(crop,cv.COLOR_BGR2HSV)
 edges=cv.Canny(g,8,20,L2gradient=True)
 ratio=np.clip(w/1230,.76,1.4)
 vents=[];rings=[]
 for k,edge in enumerate((edges,cv.morphologyEx(edges,cv.MORPH_CLOSE,ellipse(1)),cv.morphologyEx(edges,cv.MORPH_CLOSE,ellipse(3)))):
  contours=cv.findContours(edge,cv.RETR_LIST,cv.CHAIN_APPROX_SIMPLE)[0]
  for c in contours:
   if len(c)<5:continue
   xx,yy,bw,bh=cv.boundingRect(c);L=max(bw,bh);l=min(bw,bh)
   if not 6<=L<=115*ratio or not 5<=l or l/L<.26:continue
   data=params(c)
   if not data:continue
   x,y,area,hull,ha,bbox=data;px=x+x0;py=y+y0
   if body[int(py//4),int(px//4)]==0 or area/ha<.76:continue
   local=c.reshape(-1,2)+[x0,y0]
   if L<25*ratio and k<2 and l>=5 and area>.28*L*l:
    ix=int(round(x));iy=int(round(y))
    if ix<21 or iy<21 or iy>len(g)-22 or ix>g.shape[1]-22:continue
    roi=g[iy-20:iy+21,ix-20:ix+21]
    hsv=HSV[iy-20:iy+21,ix-20:ix+21]
    if np.mean((hsv[:,:,0]<=17)&(hsv[:,:,1]>=23)&(hsv[:,:,2]>=50))<.70:continue
    gy,gx=np.mgrid[-20:21,-20:21]
    R=np.hypot(gx,gy)
    dark=np.percentile(roi[ (R>l*.2)&(R<L*.75)],15)
    light=np.mean(roi[R<max(1.4,l*.18)])
    outer=np.median(roi[(R>L*.77)&(R<L*1.08)])
    contrast=min(light-dark,outer-dark)
    if contrast<6 or outer-dark<10:continue
    # Darkness coverage in the surrounding ring, reject original text/screws by local appearance.
    ang=(np.arctan2(gy,gx)+np.pi)*12/(2*np.pi)
    z=(R>max(2,l*.2))&(R<L*.87)&(roi+.57*contrast<min(light,outer))
    support=np.unique(np.floor(ang[z])).size/12
    if support<.70:continue
    score=contrast*min(L/(12*ratio),1)*support*area/ha
    rings.append(dict(p=[px,py],q=round(score,2),bbox=[bw,bh],contrast=round(float(contrast),1),support=round(float(support),2)))
   if L<32*ratio or l<15*ratio or area<340*ratio**2 or area>4950*ratio**2: continue
   res=angles_angle(c)
   if res is None:continue
   vals,harm,v=res
   a3=harm[2]
   if a3<.035 or sum(harm[[0,3,4]])>a3*1.38:continue
   q=(a3*.7-.15*sum(harm[[0,3,4]]))*((area/ha)**3)*(.97**k)*min(area/1800,1)
   verts=v+[x0,y0]
   poly=cv.approxPolyDP(c,.75,True).reshape(-1,2)+[x0,y0]
   vents.append(dict(p=[round(px,2),round(py,2)],q=round(float(q),5),bbox=[bw,bh],a3=round(float(a3),3),area=int(area),solid=round(float(area/ha),3),axes=np.round(vals,2).tolist(),verts=np.round(verts,2).tolist(),poly=poly.tolist()))
 rings=unique(rings,15);vents=unique(vents,32)
 if verbose:
  crop=im.copy()
  for q in vents:
   poly=np.int32(q['poly']).reshape(-1,1,2)
   cv.polylines(crop,[poly],True,(0,240,240) if q['q']<.024 else (0,250,80),2)
   for pt in q['verts']:cv.circle(crop,tuple(np.rint(pt).astype(int)),4,(255,60,0),-1)
  for q in rings:
   pt=tuple(np.rint(q['p']).astype(int));cv.circle(crop,pt,16,(255,210,0),2);cv.circle(crop,pt,2,(255,210,0),-1)
  # Visual diagnostics crop only; no modified source is used for calibration.
  v0=max(y0-40,0);u0=max(x0-40,0)
  view=crop[v0:min(y1+40,H),u0:min(x1+40,W)]
  z=min(1,1080/view.shape[1])
  cv.imwrite(str(verbose),cv.resize(view,None,fx=z,fy=z,interpolation=cv.INTER_AREA),[1,91])
 return dict(rings=rings,vents=vents,bounds=[x0,y0,w,h])
def demo(path):
 im=cv.imread(str(path));r=detect(im,home/(path.stem+'-check.jpg'))
 print(path.name,r['bounds'],len(r['rings']),len(r['vents']))
 (home/(path.stem+'.json')).write_text(json.dumps(r))
if __name__=='__main__':
 for path in sorted(Path('images').glob('*.jpg')):demo(path)
