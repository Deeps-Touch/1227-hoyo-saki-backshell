from pathlib import Path
import cv2 as c, numpy as np
a=c.imread('orig/Z8P_0031.JPG')
def patch(size=2000):
 h=int(size*0.44)
 y,x=np.mgrid[0:h,0:size].astype(np.float32)
 u=x/size; v=y/h
 xx=190+12*v+(506+11*v)*u
 yt=181-17*u-28*u*(1-u)
 yb=404-17*u-65*u*(1-u)
 yy=yt*(1-v)+yb*v
 q=c.remap(a,(xx+120)*4,(yy+700)*4,c.INTER_CUBIC)
 c.imwrite('proof/relief31.jpg',q,[1,99])
 c.imwrite('proof/flat31.jpg',c.resize(q,(1000,440),interpolation=c.INTER_AREA),[1,99])
patch()
